"""
tests/test_suite.py - Comprehensive Backend, AI Pipeline, RAG, Scheduler & API Tests
====================================================================================
Uses an isolated temporary SQLite database and ChromaDB directory so tests
never mutate production `data/` files.
"""

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(ROOT))

# Redirect DB & Chroma paths before importing backend modules
_TMP_DIR = Path(tempfile.mkdtemp(prefix="cadence_test_"))
import config
config.DATA_DIR = _TMP_DIR
config.DB_PATH = _TMP_DIR / "test_database.db"
config.CHROMA_DIR = _TMP_DIR / "test_chroma"
config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
# Force deterministic offline pipeline in automated tests regardless of host .env
config.GEMINI_API_KEY = ""

import backend.database as db
db.DB_PATH = config.DB_PATH
import backend.rag as rag
rag.CHROMA_DIR = config.CHROMA_DIR
rag._chroma_client = None
rag._posts_collection = None
rag._prefs_collection = None

from fastapi.testclient import TestClient
from backend.api import app
from backend.core.security import (
    create_access_token,
    decode_access_token,
    hash_password_bcrypt,
    legacy_sha256_hash,
    verify_password,
)
from backend.ai.pipeline import run_generation_pipeline
from backend.scheduler import check_and_publish_posts, schedule_post_job
from utils.helper import get_time_ago


class TestSecurityAndHelpers(unittest.TestCase):
    def test_bcrypt_and_legacy_sha256_migration(self):
        pw = "StrongPass123!"
        b_hash = hash_password_bcrypt(pw)
        ok, needs_rehash = verify_password(pw, b_hash)
        self.assertTrue(ok)
        self.assertFalse(needs_rehash)

        legacy = legacy_sha256_hash(pw)
        ok2, needs_rehash2 = verify_password(pw, legacy)
        self.assertTrue(ok2)
        self.assertTrue(needs_rehash2)

        bad, _ = verify_password("wrong", b_hash)
        self.assertFalse(bad)

    def test_jwt_roundtrip_and_tamper_rejection(self):
        tok = create_access_token({"sub": 42, "role": "admin"}, expires_hours=1)
        payload = decode_access_token(tok)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], 42)
        self.assertIsNone(decode_access_token(tok + "tamper"))

    def test_get_time_ago_multiday_fix(self):
        two_days_ago = (datetime.now() - timedelta(days=2, seconds=5)).isoformat()
        self.assertEqual(get_time_ago(two_days_ago), "2 days ago")


class TestAIPipelineAndRAG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_database()

    def test_pipeline_platform_limits_and_outputs(self):
        settings = {
            "brand_name": "MetricFlow",
            "business_niche": "Technology",
            "target_audience": "Engineering leaders",
            "writing_tone": "Professional",
            "content_goal": "Drive thoughtful replies",
            "keywords": ["engineering", "ops"],
            "brand_dos": ["Be concrete"],
            "brand_donts": ["synergy"],
            "brand_colors": "#0E0E0E, #FACC15",
            "timezone": "UTC",
        }
        out = run_generation_pipeline(
            topic="Running lean weekly engineering retros",
            settings=settings,
            platform="Twitter/X",
            tone="Conversational",
            audience="Startup CTOs",
            length_pref="short",
        )
        self.assertLessEqual(len(out["caption"]), 280)
        self.assertEqual(len(out["alternative_captions"]), 3)
        self.assertEqual(len(out["image_variants"]), 3)
        self.assertTrue(out["alt_text"])
        self.assertIn("overall", out["quality_scores"])
        self.assertIn("recommended_time", out["posting_time"])

    def test_different_topics_generate_distinct_captions_and_hashtags(self):
        settings = {
            "brand_name": "ASMCC",
            "business_niche": "Technology",
            "target_audience": "General audience",
            "writing_tone": "Professional",
            "content_goal": "Educate and engage",
            "keywords": [],
            "brand_dos": [],
            "brand_donts": [],
            "brand_colors": "#0E0E0E, #FACC15",
            "timezone": "UTC",
        }
        res_shoes = run_generation_pipeline(topic="nike shoes", settings=settings, platform="LinkedIn")
        res_space = run_generation_pipeline(topic="black holes", settings=settings, platform="LinkedIn")

        norm_shoes = res_shoes["caption"].lower().replace("nike shoes", "")
        norm_space = res_space["caption"].lower().replace("black holes", "")
        self.assertNotEqual(norm_shoes, norm_space)
        self.assertNotEqual(res_shoes["hashtags"], res_space["hashtags"])
        self.assertIn("#Nike", res_shoes["hashtags"])
        self.assertIn("#Black", res_space["hashtags"])

    def test_rag_indexing_and_duplicate_detection(self):
        rag.add_post_to_memory(
            post_id=9001,
            caption="Shipping small daily increments cuts release risk dramatically.",
            topic="Shipping small daily software releases",
            hashtags="#devops #shipping",
            status="published",
            user_id=77,
            platform="LinkedIn",
        )
        sim = rag.check_topic_similarity(
            topic="Shipping small daily software releases",
            user_id=77,
            threshold=0.70,
        )
        self.assertTrue(sim["is_duplicate"])
        self.assertGreaterEqual(sim["max_similarity"], 0.70)
        self.assertTrue(len(sim["fresh_angles"]) >= 1)


class TestSchedulerAndRetries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_database()

    def test_due_scheduled_post_publishes_and_recurs(self):
        user = db.create_user("sched@example.com", "secret123", "Sched User", email_verified=True)
        past_dt = datetime.now(timezone.utc) - timedelta(minutes=2)
        post_id = db.create_post(
            {
                "topic": "Recurring engineering tip",
                "caption": "Keep pull requests focused under 300 lines.",
                "platform": "LinkedIn",
                "status": "scheduled",
                "recurrence": "Daily",
                "scheduled_at": past_dt.isoformat(),
            },
            user_id=user["id"],
        )
        db.upsert_schedule_record(
            post_id=post_id,
            user_id=user["id"],
            scheduled_at=past_dt.isoformat(),
            frequency="Daily",
            timezone_str="UTC",
            job_id=f"publish_post_{post_id}",
            status="pending",
        )
        published_count = check_and_publish_posts()
        self.assertGreaterEqual(published_count, 1)

        updated = db.get_post(post_id, user_id=user["id"])
        self.assertEqual(updated["status"], "published")
        # Next recurring post should also be created as scheduled
        scheduled_next = db.get_all_posts(status="scheduled", user_id=user["id"])
        self.assertTrue(any(p["topic"] == "Recurring engineering tip" for p in scheduled_next))


class TestFastAPIEndpointsAndIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_database()
        cls.client = TestClient(app)

    def test_auth_isolation_crud_export(self):
        # Default open workspace works without login headers
        r_open = self.client.get("/api/posts")
        self.assertEqual(r_open.status_code, 200)

        # Invalid Bearer token is still rejected
        r_bad = self.client.get("/api/posts", headers={"Authorization": "Bearer invalid.token.value"})
        self.assertEqual(r_bad.status_code, 401)

        # User A signup
        r_a = self.client.post("/api/auth/signup", json={
            "name": "Alice",
            "email": "alice@cadence.test",
            "password": "password123",
        })
        self.assertEqual(r_a.status_code, 200)
        token_a = r_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # User B signup
        r_b = self.client.post("/api/auth/signup", json={
            "name": "Bob",
            "email": "bob@cadence.test",
            "password": "password123",
        })
        self.assertEqual(r_b.status_code, 200)
        headers_b = {"Authorization": f"Bearer {r_b.json()['access_token']}"}

        # Save settings for Alice
        r_set = self.client.post("/api/settings", headers=headers_a, json={
            "brand_name": "Alice Studio",
            "business_niche": "Technology",
            "target_audience": "Design Engineers",
            "writing_tone": "Professional",
            "posting_frequency": "Daily",
            "preferred_time": "09:15",
            "content_goal": "Educate readers",
            "brand_dos": ["Use concrete examples"],
            "brand_donts": ["fluff"],
        })
        self.assertEqual(r_set.status_code, 200)

        # Generate post for Alice
        r_gen = self.client.post("/api/ai/generate", headers=headers_a, json={
            "topic": "Design systems in small teams",
            "platform": "LinkedIn",
        })
        self.assertEqual(r_gen.status_code, 200)
        gen_data = r_gen.json()["data"]

        # Create post for Alice
        r_create = self.client.post("/api/posts", headers=headers_a, json={
            "topic": gen_data["topic"],
            "caption": gen_data["caption"],
            "hashtags": gen_data["hashtags"],
            "platform": "LinkedIn",
            "status": "draft",
            "quality_scores": gen_data["quality_scores"],
        })
        self.assertEqual(r_create.status_code, 200)
        post_id = r_create.json()["post_id"]

        # Bob MUST NOT see Alice's post
        r_bob_get = self.client.get(f"/api/posts/{post_id}", headers=headers_b)
        self.assertEqual(r_bob_get.status_code, 404)

        # Alice can reschedule, record metrics, and export CSV/PDF
        future_iso = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0).isoformat()
        r_resched = self.client.put(
            f"/api/calendar/reschedule/{post_id}",
            params={"scheduled_at": future_iso},
            headers=headers_a,
        )
        self.assertEqual(r_resched.status_code, 200)

        r_metrics = self.client.post(f"/api/posts/{post_id}/metrics", headers=headers_a, json={
            "impressions": 1000, "likes": 50, "comments": 10, "shares": 5, "clicks": 20
        })
        self.assertEqual(r_metrics.status_code, 200)
        self.assertEqual(r_metrics.json()["metric"]["engagement_rate"], 8.5)

        r_csv = self.client.get("/api/export/csv", headers=headers_a)
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("Design systems in small teams", r_csv.text)

        r_pdf = self.client.get("/api/export/pdf", headers=headers_a)
        self.assertEqual(r_pdf.status_code, 200)
        self.assertTrue(r_pdf.content.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
