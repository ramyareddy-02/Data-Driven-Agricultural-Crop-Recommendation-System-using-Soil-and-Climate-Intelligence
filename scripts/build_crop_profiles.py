"""Read the FAO EcoCrop data sheet of each of the 22 crops into rules/crop_profiles.json.

    python -m scripts.build_crop_profiles

A value missing from EcoCrop stays null. Drought ratings are from FAO Irrigation Water Management
Training Manual 3, tables 1 and 2; crops the manual does not list stay null.
"""
import html
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from ml.common import ROOT, write_json

SHEET = "https://ecocrop.apps.fao.org/ecocrop/srv/en/dataSheet?id="
CROPS = {  # classifier label: (display name, scientific name, EcoCrop id)
    "apple": ("Apple", "Malus domestica", 1407), "banana": ("Banana", "Musa sp.", 2483),
    "blackgram": ("Black gram (urad)", "Vigna mungo", 2149), "chickpea": ("Chickpea", "Cicer arietinum", 2479),
    "coconut": ("Coconut", "Cocos nucifera", 744), "coffee": ("Coffee (arabica)", "Coffea arabica", 749),
    "cotton": ("Cotton", "Gossypium hirsutum", 1160), "grapes": ("Grapes", "Vitis vinifera", 2160),
    "jute": ("Jute", "Corchorus capsularis", 4849),
    "kidneybeans": ("Kidney beans", "Phaseolus vulgaris", 1668),
    "lentil": ("Lentil", "Lens culinaris", 7209), "maize": ("Maize", "Zea mays ssp. mays", 238663),
    "mango": ("Mango", "Mangifera indica", 1416), "mothbeans": ("Moth beans", "Vigna aconitifolia", 2524),
    "mungbean": ("Mung bean (green gram)", "Vigna radiata", 2150),
    "muskmelon": ("Muskmelon", "Cucumis melo", 815), "orange": ("Orange", "Citrus sinensis", 720),
    "papaya": ("Papaya", "Carica papaya", 630),
    "pigeonpeas": ("Pigeon pea (red gram)", "Cajanus cajan", 576),
    "pomegranate": ("Pomegranate", "Punica granatum", 1829), "rice": ("Rice", "Oryza sativa", 1574),
    "watermelon": ("Watermelon", "Citrullus lanatus", 708),
}
DROUGHT = {  # label: (sensitivity category, most sensitive period)
    "banana": ("high", "throughout growth"), "rice": ("high", "head development and flowering"),
    "maize": ("medium-high", "flowering and grain filling"),
    "kidneybeans": ("medium-high", "flowering and pod filling"),
    "watermelon": ("medium-high", "flowering and fruit filling"),
    "orange": ("low-medium", "flowering and fruit setting"),
    "grapes": ("low-medium", "vegetative period and flowering"),
    "cotton": ("low", "flowering and boll formation"), "pigeonpeas": ("low", None),
}


def number(text: str):
    return float(text) if re.fullmatch(r"-?\d+(\.\d+)?", text) else None


def parse(page: str) -> dict:
    rows = []
    for row in re.findall(r"(?s)<tr>(.*?)</tr>", page):
        rows.append([html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                     for c in re.findall(r"(?s)<t[hd][^>]*>(.*?)</t[hd]>", row)])

    def limits(name):
        cells = next(r for r in rows if r and r[0] == name)[1:5]
        lo, hi, abs_lo, abs_hi = map(number, cells)
        return {"optimal": [lo, hi], "absolute": [abs_lo, abs_hi]}

    def text(name):
        row = next(r for r in rows if name in r)
        return row[row.index(name) + 1] or None

    return {"temperature_c": limits("Temperat. requir."), "annual_rainfall_mm": limits("Rainfall (annual)"),
            "ph": limits("Soil PH"), "drainage": text("Soil drainage"), "soil_depth": text("Soil depth"),
            "soil_texture": text("Soil texture")}


def profile(item) -> tuple[str, dict]:
    label, (name, scientific, eco_id) = item
    with urllib.request.urlopen(f"{SHEET}{eco_id}", timeout=60) as r:  # noqa: S310 - fixed https host
        page = r.read().decode("utf-8", "replace")
    if scientific.split(" sp.")[0] not in page:
        raise ValueError(f"EcoCrop {eco_id} is not {scientific}")
    sensitivity, period = DROUGHT.get(label, (None, None))
    return label, {"name": name, "scientific_name": scientific, "ecocrop_url": f"{SHEET}{eco_id}",
                   **parse(page), "drought_sensitivity": sensitivity, "drought_sensitive_period": period}


def main() -> None:
    with ThreadPoolExecutor(4) as pool:
        crops = dict(pool.map(profile, CROPS.items()))
    write_json(ROOT / "rules" / "crop_profiles.json",
               {"version": "1.0.0", "retrieved": date.today().isoformat(),
                "sources": ["fao-ecocrop", "fao-iwm3"], "crops": crops})
    for label, c in crops.items():
        print(label, c["temperature_c"], c["annual_rainfall_mm"], c["ph"], c["drainage"], sep=" | ")


if __name__ == "__main__":
    main()
