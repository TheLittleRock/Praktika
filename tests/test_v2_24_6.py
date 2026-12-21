import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.version import VERSION
from app.ai_service import (
    build_gemini_generation_config,
    is_paid_only_gemini_model,
    build_tier_model_plan,
    get_candidate_models,
    sanitize_ai_log_text,
    format_gemini_response_meta,
    set_ai_progress,
    get_ai_progress,
    clear_ai_progress,
)
from app.models import AIChatRequest

class TestV2246Improvements(unittest.TestCase):
    def test_version_bump_to_2_24_6(self):
        self.assertTrue(VERSION >= "2.24.6")

    def test_paid_only_model_detection(self):
        self.assertTrue(is_paid_only_gemini_model("gemini-4-neon"))
        self.assertTrue(is_paid_only_gemini_model("gemini-4-carbon"))
        self.assertTrue(is_paid_only_gemini_model("gemini-helium"))
        self.assertFalse(is_paid_only_gemini_model("gemini-4-hydrogen"))
        self.assertFalse(is_paid_only_gemini_model("gemini-3.8-flash"))
        self.assertFalse(is_paid_only_gemini_model("gemini-3.6-flash"))

    def test_generation_config_neon_and_carbon(self):
        # Neon supports LOW, MEDIUM, HIGH, XHIGH (clamps MINIMAL -> LOW)
        cfg_neon_xhigh = build_gemini_generation_config("gemini-4-neon", "XHIGH")
        self.assertEqual(cfg_neon_xhigh["thinkingConfig"]["thinkingLevel"], "XHIGH")
        self.assertEqual(cfg_neon_xhigh["maxOutputTokens"], 16384)
        self.assertNotIn("temperature", cfg_neon_xhigh)

        cfg_neon_min = build_gemini_generation_config("gemini-4-neon", "MINIMAL")
        self.assertEqual(cfg_neon_min["thinkingConfig"]["thinkingLevel"], "LOW")

        # Carbon supports LOW, MEDIUM, HIGH (clamps MINIMAL -> LOW and XHIGH -> HIGH)
        cfg_carbon_xhigh = build_gemini_generation_config("gemini-4-carbon", "XHIGH")
        self.assertEqual(cfg_carbon_xhigh["thinkingConfig"]["thinkingLevel"], "HIGH")
        self.assertEqual(cfg_carbon_xhigh["maxOutputTokens"], 16384)
        self.assertNotIn("temperature", cfg_carbon_xhigh)

        cfg_carbon_min = build_gemini_generation_config("gemini-4-carbon", "MINIMAL")
        self.assertEqual(cfg_carbon_min["thinkingConfig"]["thinkingLevel"], "LOW")

        cfg_carbon_med = build_gemini_generation_config("gemini-4-carbon", "MEDIUM")
        self.assertEqual(cfg_carbon_med["thinkingConfig"]["thinkingLevel"], "MEDIUM")

        # Helium supports LOW, MEDIUM, HIGH, XHIGH (clamps MINIMAL -> LOW; 16384 default maxOutputTokens; no temperature)
        cfg_helium_xhigh = build_gemini_generation_config("gemini-helium", "XHIGH")
        self.assertEqual(cfg_helium_xhigh["thinkingConfig"]["thinkingLevel"], "XHIGH")
        self.assertEqual(cfg_helium_xhigh["maxOutputTokens"], 16384)
        self.assertNotIn("temperature", cfg_helium_xhigh)

        cfg_helium_min = build_gemini_generation_config("gemini-helium", "MINIMAL")
        self.assertEqual(cfg_helium_min["thinkingConfig"]["thinkingLevel"], "LOW")

    def test_tier_model_plan_prioritizes_paid_for_neon_and_carbon(self):
        key_tiers = [("free", "FREE_KEY"), ("paid", "PAID_KEY")]
        candidates = get_candidate_models("gemini-4-neon")
        plan, skip_note = build_tier_model_plan(key_tiers, "gemini-4-neon", candidates, max_models_per_tier=2)
        self.assertIsNone(skip_note)
        # Paid tier must be tried FIRST with gemini-4-neon, and fall back to gemini-4-hydrogen (not 3.8-flash)
        self.assertEqual(plan[0], ("paid", "PAID_KEY", "gemini-4-neon"))
        self.assertEqual(plan[1], ("paid", "PAID_KEY", "gemini-4-hydrogen"))
        # Free tier must NEVER include gemini-4-neon or gemini-4-carbon
        free_models = [m for t, _, m in plan if t == "free"]
        self.assertNotIn("gemini-4-neon", free_models)
        self.assertNotIn("gemini-4-carbon", free_models)
        self.assertEqual(free_models[0], "gemini-4-hydrogen")
        self.assertIn("gemini-3.8-flash", free_models)

    def test_paid_only_neon_and_carbon_fallback_order(self):
        key_tiers = [("paid", "PAID_KEY")]
        for paid_model in ("gemini-4-neon", "gemini-4-carbon"):
            candidates = get_candidate_models(paid_model)
            plan, skip_note = build_tier_model_plan(key_tiers, paid_model, candidates, max_models_per_tier=3)
            self.assertIsNone(skip_note)
            models = [m for _, _, m in plan]
            self.assertEqual(models, [paid_model, "gemini-4-hydrogen", "gemini-3.8-flash"])

    def test_tier_model_plan_skips_paid_models_when_only_free_key(self):
        key_tiers = [("free", "FREE_KEY")]
        candidates = get_candidate_models("gemini-4-carbon")
        plan, skip_note = build_tier_model_plan(key_tiers, "gemini-4-carbon", candidates, max_models_per_tier=2)
        self.assertIsNotNone(skip_note)
        self.assertIn("gemini-4-carbon", skip_note)
        models = [m for _, _, m in plan]
        self.assertNotIn("gemini-4-carbon", models)
        self.assertNotIn("gemini-4-neon", models)
        self.assertEqual(models[0], "gemini-4-hydrogen")
        self.assertIn("gemini-3.8-flash", models)

    def test_tier_model_plan_keeps_free_first_for_free_models(self):
        key_tiers = [("free", "FREE_KEY"), ("paid", "PAID_KEY")]
        candidates = get_candidate_models("gemini-3.8-flash")
        plan, skip_note = build_tier_model_plan(key_tiers, "gemini-3.8-flash", candidates, max_models_per_tier=2)
        self.assertIsNone(skip_note)
        self.assertEqual(plan[0], ("free", "FREE_KEY", "gemini-3.8-flash"))

    def test_frontend_contains_neon_carbon_and_pdf_race_guards(self):
        root = Path(__file__).resolve().parent.parent
        html = (root / "app" / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('value="gemini-4-neon"', html)
        self.assertIn('value="gemini-4-carbon"', html)
        self.assertIn('value="gemini-helium"', html)

        app_js = (root / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("'gemini-4-neon'", app_js)
        self.assertIn("'gemini-4-carbon'", app_js)
        self.assertIn("'gemini-helium'", app_js)
        self.assertIn("_openStudioSeq", app_js)

        pdf_js = (root / "app" / "static" / "js" / "pdf_viewer.js").read_text(encoding="utf-8")
        self.assertIn("_loadToken", pdf_js)
        self.assertIn("_renderToken", pdf_js)
        self.assertIn("RenderingCancelledException", pdf_js)

        css = (root / "app" / "static" / "css" / "app.css").read_text(encoding="utf-8")
        self.assertIn("flex-shrink: 0;", css)

    def test_ai_prompts_forbid_r2_and_enforce_tykani(self):
        root = Path(__file__).resolve().parent.parent
        ai_src = (root / "app" / "ai_service.py").read_text(encoding="utf-8")
        # Must NOT require R²
        self.assertNotIn("a koeficient determinace (R²)", ai_src)
        # Must explicitly forbid counting missing R² as a mistake
        self.assertIn("ZÁKAZ R²", ai_src)
        # Must enforce tykání and not have vykání in few-shot examples
        self.assertIn("VŽDY TYKEJ", ai_src)
        self.assertNotIn("zaokrouhlete výsledek", ai_src)
        self.assertNotIn("rozeberte konkrétní vlivy", ai_src)
        self.assertNotIn("používejte neosobní trpný rod", ai_src)

    def test_chat_model_selector_and_diagnostics(self):
        # AIChatRequest accepts explicit model override
        req = AIChatRequest(message="Zkontroluj graf", thinking_level="MEDIUM", model="gemini-4-neon")
        self.assertEqual(req.model, "gemini-4-neon")

        # Sanitizer must strip raw API keys from URLs and error strings
        leaked_url = "https://generativelanguage.googleapis.com/v1beta/models/x:generateContent?key=AIzaSyDummySecretKey1234567890abcd"
        self.assertNotIn("AIzaSyDummySecretKey", sanitize_ai_log_text(leaked_url))
        self.assertIn("[REDACTED]", sanitize_ai_log_text(leaked_url))

        leaked_aq = "Error using AQ.Ab8RN6DummySecretKey1234567890abcdefg failed"
        self.assertNotIn("AQ.Ab8RN6Dummy", sanitize_ai_log_text(leaked_aq))
        self.assertIn("[REDACTED_KEY]", sanitize_ai_log_text(leaked_aq))

        # Usage metadata formatter
        meta = format_gemini_response_meta({
            "candidates": [{"finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 1200, "candidatesTokenCount": 450, "thoughtsTokenCount": 300}
        })
        self.assertIn("finish=STOP", meta)
        self.assertIn("in:1200/out:450/think:300", meta)

        # UI and backend wiring
        root = Path(__file__).resolve().parent.parent
        html = (root / "app" / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="ai-chat-model-select"', html)

        app_js = (root / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("ai-chat-model-select", app_js)
        self.assertIn("model: chatModelVal", app_js)

        ai_src = (root / "app" / "ai_service.py").read_text(encoding="utf-8")
        self.assertIn('action="ai_chat_attempt_failed"', ai_src)
        self.assertIn('action="ai_analysis_attempt_failed"', ai_src)
        self.assertIn("požadovaný '{preferred_model}' selhal: {last_error}", ai_src)

    def test_ai_progress_tracking_and_persistent_timer(self):
        proto_id = 999999
        clear_ai_progress(proto_id)
        self.assertIsNone(get_ai_progress(proto_id))

        set_ai_progress(proto_id, "calling_model", "Čekám na odpověď...", model="gemini-4-neon", attempt=1, thinking_level="MEDIUM", key_tier="paid", reset_timer=True)
        p1 = get_ai_progress(proto_id)
        self.assertIsNotNone(p1)
        self.assertEqual(p1["stage"], "calling_model")
        self.assertEqual(p1["model"], "gemini-4-neon")
        self.assertEqual(p1["thinking_level"], "MEDIUM")
        self.assertEqual(p1["key_tier"], "paid")
        self.assertGreaterEqual(p1["elapsed_seconds"], 0)
        first_started = p1["started_at"]

        # Updating stage without reset_timer must preserve started_at, model, thinking_level, key_tier
        set_ai_progress(proto_id, "parsing_json", "Odpověď přijata, parsuji JSON...")
        p2 = get_ai_progress(proto_id)
        self.assertEqual(p2["stage"], "parsing_json")
        self.assertEqual(p2["started_at"], first_started)
        self.assertEqual(p2["model"], "gemini-4-neon")
        self.assertEqual(p2["thinking_level"], "MEDIUM")
        self.assertEqual(p2["key_tier"], "paid")

        clear_ai_progress(proto_id)
        self.assertIsNone(get_ai_progress(proto_id))

        root = Path(__file__).resolve().parent.parent
        html = (root / "app" / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="ai-drawer-model-select"', html)
        self.assertIn("Použito:", html)

        app_js = (root / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("stopAIPolling", app_js)
        self.assertIn("updateConfiguredAIBadge", app_js)
        self.assertIn("⏳ Probíhá:", app_js)
        self.assertIn("data.progress.elapsed_seconds", app_js)
        self.assertIn("data.progress.stage_label", app_js)
        self.assertIn("ai-drawer-model-select", app_js)
        self.assertIn("&model=", app_js)

if __name__ == "__main__":
    unittest.main()
