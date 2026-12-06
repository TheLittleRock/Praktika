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
)

class TestV2246Improvements(unittest.TestCase):
    def test_version_bump_to_2_24_6(self):
        self.assertTrue(VERSION >= "2.24.6")

    def test_paid_only_model_detection(self):
        self.assertTrue(is_paid_only_gemini_model("gemini-4-neon"))
        self.assertTrue(is_paid_only_gemini_model("gemini-4-carbon"))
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

    def test_tier_model_plan_prioritizes_paid_for_neon_and_carbon(self):
        key_tiers = [("free", "FREE_KEY"), ("paid", "PAID_KEY")]
        candidates = get_candidate_models("gemini-4-neon")
        plan, skip_note = build_tier_model_plan(key_tiers, "gemini-4-neon", candidates, max_models_per_tier=2)
        self.assertIsNone(skip_note)
        # Paid tier must be tried FIRST with gemini-4-neon
        self.assertEqual(plan[0], ("paid", "PAID_KEY", "gemini-4-neon"))
        # Free tier must NEVER include gemini-4-neon or gemini-4-carbon
        free_models = [m for t, _, m in plan if t == "free"]
        self.assertNotIn("gemini-4-neon", free_models)
        self.assertNotIn("gemini-4-carbon", free_models)
        self.assertIn("gemini-3.8-flash", free_models)

    def test_tier_model_plan_skips_paid_models_when_only_free_key(self):
        key_tiers = [("free", "FREE_KEY")]
        candidates = get_candidate_models("gemini-4-carbon")
        plan, skip_note = build_tier_model_plan(key_tiers, "gemini-4-carbon", candidates, max_models_per_tier=2)
        self.assertIsNotNone(skip_note)
        self.assertIn("gemini-4-carbon", skip_note)
        models = [m for _, _, m in plan]
        self.assertNotIn("gemini-4-carbon", models)
        self.assertNotIn("gemini-4-neon", models)
        self.assertEqual(models[0], "gemini-3.8-flash")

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

        app_js = (root / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("'gemini-4-neon'", app_js)
        self.assertIn("'gemini-4-carbon'", app_js)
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

if __name__ == "__main__":
    unittest.main()
