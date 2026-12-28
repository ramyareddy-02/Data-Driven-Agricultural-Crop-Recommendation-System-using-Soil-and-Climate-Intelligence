"""Regional decision support: explicit, sourced rules. Independent of the machine-learning model."""
from pathlib import Path

from ml.common import ROOT, read_json

RULES = ROOT / "rules"


class Advisor:
    def __init__(self, folder: Path = RULES):
        self.sources = read_json(folder / "sources.json")
        zones = read_json(folder / "telangana_zones.json")
        self.zones, self.zone_notes, self.zone_source = zones["zones"], zones["notes"], zones["source"]
        rules = read_json(folder / "landscape_precautions.json")
        self.rules, self.rules_version = rules["rules"], rules["version"]
        self.crops = read_json(folder / "crop_profiles.json")["crops"]
        self.district_zone = {d: z for z, info in self.zones.items() for d in info["districts"]}

    def cite(self, ids: list[str], crop: str | None = None) -> list[dict]:
        out = [{"id": i, **self.sources[i]} for i in ids]
        for source in out:  # link straight to the crop's own data sheet
            if crop and source["id"] == "fao-ecocrop":
                source["url"] = self.crops[crop]["ecocrop_url"]
        return out

    def advise(self, crops: list[str], values: dict, zone: str | None, landscape: str | None,
               season: str | None, irrigation: str | None) -> list[dict]:
        """Every rule whose conditions all match, with the facts that triggered it."""
        facts = {"zone": zone, "landscape": landscape, "season": season, "irrigation": irrigation}
        words = {"season": season, "ph": f"{values['ph']:g}", "temperature": f"{values['temperature']:g}"}
        if zone:
            z = self.zones[zone]
            words |= {"zone": z["name"], "rain": z["annual_rainfall_mm"]["mean"],
                      "sw": z["southwest_monsoon_share_pct"], "zone_temp": _range(z["annual_mean_temperature_c"])}
        out = [self._advice(r, facts, words) for r in self.rules if r["scope"] == "field" and _match(r, facts)]
        for crop in crops:
            crop_facts, crop_words = self._crop_facts(crop, values, zone)
            crop_facts |= facts
            out += [self._advice(r, crop_facts, words | crop_words, crop)
                    for r in self.rules if r["scope"] == "crop" and _match(r, crop_facts)]
        return out

    def _advice(self, rule, facts, words, crop=None) -> dict:
        return {"rule_id": rule["id"], "rule_version": rule["version"], "category": rule["category"],
                "scope": rule["scope"], "crop": crop, "title": rule["title"].format(**words),
                "guidance": rule["guidance"].format(**words),
                "triggered_by": {k: facts[k] for k in rule["when"] if facts.get(k) is not None},
                "sources": self.cite(rule["sources"], crop)}

    def _crop_facts(self, crop: str, values: dict, zone: str | None) -> tuple[dict, dict]:
        c = self.crops[crop]
        rain, temp, ph = c["annual_rainfall_mm"], c["temperature_c"], c["ph"]
        facts = {
            "crop_drainage": {"w": "well", "p": "poor"}.get((c["drainage"] or " ")[0]),
            "crop_drought": c["drought_sensitivity"],
            "crop_ph_fit": _fit(values["ph"], ph),
            "crop_temp_fit": _fit(values["temperature"], temp),
        }
        if zone:
            z = self.zones[zone]
            mean = z["annual_rainfall_mm"]["mean"]
            facts["crop_rain_fit"] = ("below_absolute" if mean < rain["absolute"][0] else
                                      "below_optimal" if mean < rain["optimal"][0] else "adequate")
            coolest = z["annual_mean_temperature_c"][0]
            facts["crop_zone_temp_fit"] = "above_optimal" if coolest > temp["optimal"][1] else "adequate"
        words = {"crop": c["name"], "drought": c["drought_sensitivity"],
                 "period": c["drought_sensitive_period"], "rain_abs": f"{rain['absolute'][0]:g}",
                 "rain_opt": f"{rain['optimal'][0]:g}", "ph_opt": _range(ph["optimal"]),
                 "ph_abs": _range(ph["absolute"]), "temp_opt": _range(temp["optimal"]),
                 "temp_abs": _range(temp["absolute"])}
        return facts, words


def _match(rule: dict, facts: dict) -> bool:
    # A null in the allowed list means the rule also applies when the user left that field blank.
    return all(facts.get(key) in allowed for key, allowed in rule["when"].items())


def _fit(value: float, limits: dict) -> str:
    if not limits["absolute"][0] <= value <= limits["absolute"][1]:
        return "outside_absolute"
    return "within" if limits["optimal"][0] <= value <= limits["optimal"][1] else "outside_optimal"


def _range(pair) -> str:
    return f"{pair[0]:g} to {pair[1]:g}"
