import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class JavaScriptSyntaxTests(unittest.TestCase):
    def check_js(self, source, label):
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as handle:
            handle.write(source)
            handle.flush()
            result = subprocess.run(["node", "--check", handle.name], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, f"{label}: {result.stderr}")

    def test_api_and_library_javascript(self):
        for folder in ("api", "lib"):
            for path in (ROOT / folder).glob("*.js"):
                with self.subTest(file=str(path.relative_to(ROOT))):
                    result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_inline_page_scripts(self):
        for relative in ("index.html", "public/index.html", "portal-sp9482x.html", "public/portal-sp9482x.html"):
            html = (ROOT / relative).read_text(encoding="utf-8")
            scripts = re.findall(r"<script(?:\\s[^>]*)?>([\\s\\S]*?)</script>", html, flags=re.I)
            inline = [script for script in scripts if script.strip()]
            self.assertTrue(inline, f"No inline script found in {relative}")
            for index, script in enumerate(inline):
                with self.subTest(file=relative, script=index):
                    self.check_js(script, relative)

if __name__ == "__main__":
    unittest.main()
