#!/usr/bin/env python3
"""Assign parentCategory (therapeutic) from ADS PL sheet; keep dosage form as subcategory."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "medicines.json"

# Display names for parent categories (from ADS PL sheet)
PARENTS = [
    "ED Medicines",
    "Steroids",
    "Anti Parasitic",
    "Anti Anxiety",
    "Pain Killers",
    "Sleeping Pills",
    "Weight Loss",
    "Antibiotics",
    "Anti Diabetics",
    "Antihypertensive",
    "Human Growth Hormones",
    "Skin Care",
    "Antiemetics",
    "Anti Cancer",
    "Antiviral",
    "HIV Drugs",
    "Cardiac",
    "Fertility",
    "Thyroid",
    "Insulin",
    "General Medicines",
]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def form_from_text(blob: str) -> str | None:
    # Non-medicine and less common forms, checked first so a "surgical mesh"
    # or "nasal spray" isn't filed under Tablets or Syrups.
    if re.search(
        r"\b(mesh|sutures?|surgical|gloves?|catheter|stapler|bandage|dressing|cannula|test kit|"
        r"oximeter|thermometer|mask|burs|instruments?|pouch|ppe|machine|syringes?|hemostatic|"
        r"orthodontic|glue)\b",
        blob,
    ):
        return "Surgical Products"
    if "inhaler" not in blob and re.search(r"\b(spray|nebuli[sz]er)\b", blob):
        return "Sprays"
    if re.search(r"\b(powder|sachet|granules)\b", blob) and "inject" not in blob:
        return "Powders"
    if re.search(r"\b(shampoo|serum|foam|face ?wash|topical|scalp|soap)\b", blob) or (
        "solution" in blob and re.search(r"\b(minoxidil|hair)\b", blob)
    ):
        return "Creams"
    if "jelly" in blob:
        return "Oral Jelly"
    if "inhaler" in blob or "rotacap" in blob:
        return "Inhalers"
    if any(x in blob for x in ("eye drop", "ophthalmic")):
        return "Eye Drops"
    if any(x in blob for x in ("syrup", "suspension", "solution")) and "inject" not in blob:
        return "Syrups"
    if re.search(r"\b(cream|gel|ointment|lotion)\b", blob):
        return "Creams"
    if any(x in blob for x in ("capsule", "softgel")) or re.search(r"\bcaps?\b", blob):
        return "Capsules"
    if re.search(r"\b(injections?|inj|vials?|ampoules?|kwikpen|pen|infusion|lyophili[sz]ed)\b", blob):
        return "Injections"
    if re.search(r"\b(tablets?|tabs?|pills?)\b", blob):
        return "Tablets"
    return None


def dosage_subcategory(m: dict) -> str:
    """Keep/repair dosage-form subcategory."""
    existing = (m.get("category") or "").strip()
    dosage_forms = {
        "Tablets",
        "Capsules",
        "Injections",
        "Creams",
        "Oral Jelly",
        "Syrups",
        "Eye Drops",
        "Inhalers",
        "Pharmaceutical Medicines",
    }
    if existing in dosage_forms and existing != "Pharmaceutical Medicines":
        return existing

    name = (m.get("name") or "").lower()
    blob = " ".join(
        [
            name,
            m.get("dosageForm") or "",
            m.get("packaging") or "",
        ]
    ).lower()

    # The product name is the most reliable signal; supplier "Form" fields are
    # sometimes wrong (dental burs listed as a syrup), so they come second.
    for text in (name, blob):
        form = form_from_text(text)
        if form:
            return form
    if existing:
        return existing
    # Last resort: the category the supplier listed the product under.
    hint = " ".join(m.get("sourceCategories") or []).lower()
    for word, form in (
        ("surgical", "Surgical Products"),
        ("inhaler", "Inhalers"),
        ("eye drop", "Eye Drops"),
        ("syrup", "Syrups"),
        ("cream", "Creams"),
        ("ointment", "Creams"),
        ("capsule", "Capsules"),
        ("injection", "Injections"),
    ):
        if word in hint:
            return form
    return "Tablets"


# Keyword rules: first match wins (order matters — more specific first)
RULES: list[tuple[str, list[str]]] = [
    (
        "ED Medicines",
        [
            "sildenafil", "tadalafil", "vardenafil", "avanafil", "dapoxetine",
            "cenforce", "kamagra", "vidalista", "tadalista", "vilitra", "varditra",
            "suhagra", "lovegra", "fildena", "malegra", "manforce", "vigora",
            "eriacata", "eriacta", "silvitra", "super vidalista", "toptada",
            "tadaflo", "tastylia", "tadarise", "vitara", "abhiforce", "hiforce",
            "red force", "maxxima", "vega", "erectile", "impotence",
        ],
    ),
    (
        "Steroids",
        [
            "testosterone", "nandrolone", "trenbolone", "oxandrolone", "stanozolol",
            "boldenone", "methenolone", "drostanolone", "anavar", "deca", "sustanon",
            "primobol", "trenarix", "test e", "testosterone enanthate", "clenbuterol",
            "prednisolone", "methylprednisolone", "steroid",
        ],
    ),
    (
        "Anti Parasitic",
        [
            "ivermectin", "albendazole", "fenbendazole", "mebendazole", "niclosamide",
            "iverheal", "iverjohn", "iverzoom", "covimectin", "evimectin", "wormistar",
            "antiparasitic", "anti parasitic", "anthelmint",
        ],
    ),
    (
        "Anti Anxiety",
        [
            "modafinil", "armodafinil", "atomoxetine", "tofisopam", "nortriptyline",
            "buspirone", "buspin", "tofiso", "modafeel", "modalert", "waklert",
            "anxiety", "sertraline", "serta", "bupropion", "venlafaxine", "venlor",
            "quetiapine", "asprito",
        ],
    ),
    (
        "Pain Killers",
        [
            "tapentadol", "carisoprodol", "gabapentin", "pregabalin", "pain o soma",
            "baclofen", "baclosign", "aceclofenac", "diclofenac", "paracetamol",
            "amitriptyline", "gabasign", "gabatop", "pregarica", "soma", "prosoma",
            "painkiller", "pain killer", "lornoxicam", "etoricoxib",
        ],
    ),
    (
        "Sleeping Pills",
        [
            "zopiclone", "eszopiclone", "melatonin", "zopinap", "zopisign", "hypnite",
            "sleepose", "sleeping", "insomnia",
        ],
    ),
    (
        "Weight Loss",
        [
            "semaglutide", "tirzepatide", "orlistat", "rybelsus", "mounjaro", "fitaro",
            "semalix", "olisat", "slimtop", "weight loss", "dulaglutide", "trulicity",
        ],
    ),
    (
        "Antibiotics",
        [
            "azithromycin", "amoxicillin", "amoxycillin", "clindamycin", "ciprofloxacin",
            "levofloxacin", "metronidazole", "cephalexin", "azee", "azicip", "antibiotic",
            "paraxin", "chloramphenicol",
        ],
    ),
    (
        "Anti Diabetics",
        [
            "metformin", "glimepiride", "sitagliptin", "vildagliptin", "dapagliflozin",
            "empagliflozin", "acarbose", "repaglinide", "voglibose", "diabetes", "diabetic",
            "glucophage", "metfor", "jalra", "trajenta", "forxiga", "jardiance", "galvus",
            "novonorm", "glucobay",
        ],
    ),
    (
        "Antihypertensive",
        [
            "telmisartan", "amlodipine", "losartan", "olmesartan", "azilsartan", "valsartan",
            "hydrochlorothiazide", "nifedipine", "diltiazem", "carvedilol", "prazosin",
            "clonidine", "ivabradine", "cilnidipine", "telma", "amlip", "amlovas",
            "antihypertensive", "hypertension", "blood pressure",
        ],
    ),
    (
        "Human Growth Hormones",
        [
            "somatropin", "growth hormone", "norditropin", "zomacton", "eutropin",
            "headon", "shreetropin", "hgh",
        ],
    ),
    (
        "Skin Care",
        [
            "tretinoin", "hydroquinone", "isotretinoin", "tazarotene", "benzoyl",
            "melasma", "tretiheal", "retino", "triluma", "melalite", "skin cream",
            "acne", "dermatology",
        ],
    ),
    (
        "Antiemetics",
        ["ondansetron", "antiemetic", "ondaheal"],
    ),
    (
        "Anti Cancer",
        [
            "bortezomib", "bicalutamide", "carfilzomib", "axitinib", "olaparib",
            "sorafenib", "imatinib", "sunitinib", "lenalidomide", "tamoxifen",
            "letrozole", "abiraterone", "chlorambucil", "anti cancer", "anticancer",
            "borviz", "soranib", "imatib", "sutinat", "cancer",
            "thalidomide", "thalix", "acalabrutinib", "acabrunat",
        ],
    ),
    (
        "Antiviral",
        [
            "sofosbuvir", "ledipasvir", "daclatasvir", "entecavir", "acyclovir",
            "valganciclovir", "ganciclovir", "valgan",
            "hepcinat", "ledifos", "antiviral", "hepatitis",
        ],
    ),
    (
        "HIV Drugs",
        [
            "dolutegravir", "tenofovir", "emtricitabine", "efavirenz", "lamivudine",
            "abacavir", "hiv", "viropil", "teevir", "tafero", "inbec",
        ],
    ),
    (
        "Cardiac",
        [
            "atorvastatin", "rosuvastatin", "nicorandil", "clopidogrel", "aspirin",
            "cardiac", "cardiovascular", "tranexamic", "enoxaparin",
        ],
    ),
    (
        "Fertility",
        [
            "clomiphene", "letrozole", "hcg", "human chorionic", "hucog", "fertigyn",
            "fertility", "ovral", "yasmin", "desogestrel", "progynova",
        ],
    ),
    (
        "Thyroid",
        ["thyroxine", "thyronorm", "thyrox", "thyroid", "methimazole"],
    ),
    (
        # Insulin products are listed with the other diabetes medicines.
        "Anti Diabetics",
        ["insulin", "novorapid", "basalog", "apidra", "humapen", "novopen", "fiasp"],
    ),
]


# Products whose keywords point the wrong way. Tenofovir is matched as an HIV
# drug, but these two are hepatitis B products.
OVERRIDES = {
    "25mg-tafnat-tenofovir-alafenamide-tablet-152588": "Antiviral",
    "300mg-tenof-tenofovir-tablet-149797": "Antiviral",
    # Kept where they were filed before keywords switched to whole-word matching.
    "50mg-enclomisign-enclomiphene-tablets-145233": "Fertility",
    "finast-5mg-tablet-232630": "Steroids",
}


# Supplier category names (mymedstores.com) that map cleanly onto ours.
SOURCE_CATEGORY_PARENTS = {
    norm(k): v
    for keys, v in [
        (["Anti Cancer Injections", "Anti Cancer Medicines", "Anti Cancer Drugs", "Anti Cancer",
          "Oncology Medicine", "Anti Cancer Medicine", "Oncology Drugs", "Anti Cancer Drug",
          "Anti Cancer Tablet And Injection", "Cancer Drug", "Ancology Product"], "Anti Cancer"),
        (["Anti Hiv Medicine", "Anti Hiv Drugs", "Anti Hiv Tablets"], "HIV Drugs"),
        (["Erectile Dysfunction Drugs", "Erectile Dysfunction Medicine"], "ED Medicines"),
        (["Steroids And Hormones Medicines", "Steriod", "Steroids"], "Steroids"),
        (["Anti Diabetic Medicines"], "Anti Diabetics"),
        (["Anti Hypertensive Medicines"], "Antihypertensive"),
        (["Cardiac Drugs"], "Cardiac"),
        (["Antibiotic Injections", "Anti Biotic And Anti Bacterial Drugs", "Antibiotics",
          "Antibiotic Medicines"], "Antibiotics"),
        (["Skin Care", "Skin Cream", "Skin Care Ointment And Drugs", "Pharmaceutical Cream"], "Skin Care"),
        (["Weight Loss Medicines"], "Weight Loss"),
        (["Anti Malarial Medicines"], "Anti Parasitic"),
        (["Anti Depressants"], "Anti Anxiety"),
        (["Covid Care", "COVID 19 Products"], "Antiviral"),
        (["Womens Health"], "Fertility"),
    ]
    for k in keys
}


def has_kw(kw: str, text: str) -> bool:
    # Whole words only: "soma" (Pain O Soma) must not match "somatropin".
    return f" {norm(kw)} " in f" {text} "


def classify_parent(m: dict) -> str:
    if m.get("slug") in OVERRIDES:
        return OVERRIDES[m["slug"]]
    # Match the product's own name and composition first. Descriptions often
    # mention other drugs or conditions (a bortezomib leaflet mentions
    # steroids, a sunitinib one mentions sleeping problems), so searching them
    # first put products in the wrong category.
    core = norm(
        " ".join(
            [
                m.get("name") or "",
                m.get("composition") or "",
                m.get("brand") or "",
            ]
        )
    )
    blob = norm(
        " ".join(
            [
                core,
                m.get("indiaMartCategory") or "",
                m.get("description") or "",
                " ".join((m.get("specs") or {}).values()),
            ]
        )
    )
    for parent, keywords in RULES:
        for kw in keywords:
            if has_kw(kw, core):
                return parent
    # The supplier's own category is a better hint than keywords buried in a
    # long description, so try it before the description.
    for source_cat in m.get("sourceCategories") or []:
        parent = SOURCE_CATEGORY_PARENTS.get(norm(source_cat))
        if parent:
            return parent
    for parent, keywords in RULES:
        for kw in keywords:
            if has_kw(kw, blob):
                return parent
    return "General Medicines"


def main() -> None:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    parents = Counter()
    for m in data:
        parent = classify_parent(m)
        sub = dosage_subcategory(m)
        m["parentCategory"] = parent
        m["category"] = sub  # subcategory = dosage form
        if not m.get("dosageForm"):
            # singular-ish display
            m["dosageForm"] = sub.rstrip("s") if sub.endswith("s") and sub != "Eye Drops" else sub
        parents[parent] += 1

    DATA.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Classified", len(data), "medicines")
    print("\nParent categories:")
    for name, n in parents.most_common():
        print(f"  {n:4d}  {name}")
    print("\nSubcategories (dosage forms):")
    for name, n in Counter(m["category"] for m in data).most_common():
        print(f"  {n:4d}  {name}")


if __name__ == "__main__":
    main()
