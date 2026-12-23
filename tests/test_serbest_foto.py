"""Serbest lisanslı kişi/kurum fotoğrafı ve doygun fotoğraf (ağ yok). Çalıştır: python3 tests/test_serbest_foto.py"""
import io
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import serbest_foto as s  # noqa: E402
from media_hd import image_has_color_noise  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

ART = {"title": "Bakan Gürlek milletvekilleri ile bir araya geldi", "summary": "Adalet Bakanı Akın Gürlek açıklama yaptı."}
assert s.subjects(ART)[0] == ("Akın Gürlek", True), s.subjects(ART)
assert s.subjects({"title": "Merkez Bankası faiz kararını açıkladı", "summary": ""})[0] == ("Türkiye Cumhuriyet Merkez Bankası", False)
assert not s.subjects({"title": "Bakan Gürlek konuştu", "summary": "Akın Gürlek."})  # unvansız ad: yanlış kişi riski

buf = io.BytesIO()
Image.effect_noise((1280, 720), 40).convert("RGB").save(buf, "JPEG")


class Resp:
    def __init__(self, js=None, content=b""):
        self.status_code, self._js, self.content = 200, js, content

    def json(self):
        return self._js


def net(extract, lic):
    def get(url, params=None, **_kw):
        if "tr.wikipedia" in url:
            return Resp({"query": {"pages": {"1": {"pageimage": "A.jpg", "extract": extract}}}})
        if "commons" in url:
            meta = {"LicenseShortName": {"value": lic}, "Artist": {"value": "<a>Ali</a>"}}
            return Resp({"query": {"pages": {"2": {"imageinfo": [{"thumburl": "https://u/a.jpg", "extmetadata": meta}]}}}})
        return Resp(content=buf.getvalue())
    return type("R", (), {"get": staticmethod(get)})


os.chdir(tempfile.mkdtemp())
out = Path("f.jpg")
assert s.fetch(ART, out, net("Türk siyasetçi ve bakan.", "CC BY 4.0")) and s.credit == "Foto: Ali / Wikimedia Commons (CC BY 4.0)"
s.reset()
assert s.fetch(ART, out, net("Türk siyasetçi.", "Public domain")) and s.credit == ""
assert not s.fetch(ART, out, net("Türk siyasetçi.", "CC BY-SA 4.0"))
assert not s.fetch(ART, out, net("Türk futbolcu.", "CC0"))  # aynı adlı başka kişi

# Kırmızı bayraklı/kırmızı koltuklu gerçek fotoğraf gürültü sayılmaz; dijital kar sayılır
red = Image.new("RGB", (1280, 720), (120, 110, 100))
d = ImageDraw.Draw(red)
for x in range(0, 1280, 320):
    d.rectangle([x + 30, 60, x + 250, 420], fill=(225, 20, 30))
assert not image_has_color_noise(red)[0], image_has_color_noise(red)
random.seed(1)
snow = Image.new("RGB", (480, 270))
snow.putdata([(random.choice((0, 255)), random.choice((0, 255)), random.choice((0, 255))) for _ in range(480 * 270)])
assert image_has_color_noise(snow)[0]
print("Serbest fotoğraf ve gürültü: tamam")
