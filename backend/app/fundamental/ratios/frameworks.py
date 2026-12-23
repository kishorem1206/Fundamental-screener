"""The 82 reference frameworks (`frameworks.json`, built by scripts/build_ratio_frameworks.py), and which of them an NSE
basic industry points to (roadmap I2 and I3; docs/audits/industry-ratios/BUSINESS_MODEL_CLASSIFICATION_AUDIT.md)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).with_name("frameworks.json")
GENERAL = "band.general_industry"

# NSE basic industry -> the one business model its companies share. Provisional: figures are described, never ranked.
PROVISIONAL: dict[str, str] = {
    "Cables - Electricals": "bm.electrical_cables_and_wires",
    "Compressors, Pumps & Diesel Engines": "bm.industrial_pumps_compressors_and_engines",
    "Castings & Forgings": "bm.castings_and_forgings", "Civil Construction": "bm.civil_construction_and_epc",
    "Auto Components & Equipments": "bm.automotive_components", "Tyres & Rubber Products": "bm.automotive_components",
    "Iron & Steel Products": "bm.steel_downstream_products", "Iron & Steel": "bm.steel_production",
    "Sponge Iron": "bm.steel_production", "Pig Iron": "bm.steel_production", "Specialty Chemicals": "bm.specialty_chemicals",
    "Commodity Chemicals": "bm.commodity_chemicals_and_petrochemicals", "Petrochemicals": "bm.commodity_chemicals_and_petrochemicals",
    "Pesticides & Agrochemicals": "bm.crop_protection_and_agrochemicals", "Fertilizers": "bm.fertilizers",
    "Packaging": "bm.packaging_manufacturing", "Garments & Apparels": "bm.garments_and_apparel_manufacturing",
    "Other Textile Products": "bm.textile_products_and_materials", "Computers - Software & Consulting": "bm.it_consulting_and_services",
    "Software Products": "bm.software_products", "IT Enabled Services": "bm.it_enabled_and_business_process_services",
    "Business Process Outsourcing (BPO)/ Knowledge Process Outsourcing (KPO)": "bm.it_enabled_and_business_process_services",
    "Packaged Foods": "bm.packaged_food_and_consumer_brands", "Personal Care": "bm.personal_care_brands",
    "Breweries & Distilleries": "bm.breweries_and_distilleries", "Sugar": "bm.sugar_and_integrated_ethanol",
    "Speciality Retail": "bm.specialty_retail", "Gems, Jewellery And Watches": "bm.jewellery_retail_and_manufacturing",
    "Residential, Commercial Projects": "bm.real_estate_developers", "Paper & Paper Products": "bm.paper_and_paper_products",
    "Household Appliances": "bm.household_appliances", "Paints": "bm.paints_and_coatings",
    "Passenger Cars & Utility Vehicles": "bm.vehicle_manufacturers", "2/3 Wheelers": "bm.vehicle_manufacturers",
    "Commercial Vehicles": "bm.vehicle_manufacturers", "Tractors": "bm.vehicle_manufacturers",
    "Plastic Products - Industrial": "bm.plastic_and_polymer_products", "Plastic Products - Consumer": "bm.plastic_and_polymer_products",
    "Cement & Cement Products": "bm.cement_manufacturing", "Hotels & Resorts": "bm.hotels_and_resorts", "Hospital": "bm.hospitals",
    "Logistics Solution Provider": "bm.logistics_and_freight_services", "Life Insurance": "bm.life_insurance",
    "Ship Building & Allied Services": "bm.defence_shipbuilding",
}
_DEFENCE = ("bm.defence_aerospace_and_maintenance", "bm.defence_electronics", "bm.defence_weapons_systems", "bm.defence_shipbuilding")
_EMS = ("bm.high_volume_ems", "bm.high_value_ems")
# NSE basic industry -> the models its companies are split across (a person decides), or () for a catch-all industry.
REVIEW: dict[str, tuple[str, ...]] = {
    "Aerospace & Defense": (*_DEFENCE, "bm.high_value_ems"),
    "Heavy Electrical Equipment": ("bm.power_equipment_and_systems", "bm.wind_turbine_manufacturing_and_projects"),
    "Other Electrical Equipment": (*_EMS, "bm.discrete_semiconductor_devices", "bm.power_equipment_and_systems"),
    "Consumer Electronics": ("bm.high_volume_ems",),
    "Industrial Products": _EMS, "Computers Hardware & Equipments": ("bm.semiconductor_design_services", *_EMS),
    "General Insurance": ("bm.general_insurance", "bm.health_insurance", "bm.reinsurance"),
    "Pharmaceuticals": ("bm.branded_finished_formulations", "bm.pharmaceutical_api_and_intermediates",
                        "bm.contract_research_and_pharmaceutical_manufacturing"),
    "Healthcare Research, Analytics & Technology": ("bm.contract_research_and_pharmaceutical_manufacturing",),
    "Diversified": (), "Diversified Commercial Services": (), "Trading & Distributors": (), "Other Industrial Products": (),
    "Investment Company": (), "Holding Company": (), "Other Financial Services": (),
}
# NSE basic industry -> a reference band, for industries without a business-model framework.
BAND: dict[str, str] = {
    **dict.fromkeys(("Private Sector Bank", "Public Sector Bank", "Other Bank"), "band.banks"),
    **dict.fromkeys(("Non Banking Financial Company (NBFC)", "Housing Finance Company", "Microfinance Institutions",
                     "Financial Institution"), "band.nbfcs_and_housing_finance"),
    **dict.fromkeys(("Aluminium", "Copper", "Zinc", "Diversified Metals", "Industrial Minerals", "Coal", "Ferro & Silica Manganese",
                     "Precious Metals"), "band.metals_and_mining"),
    **dict.fromkeys(("Power Generation", "Integrated Power Utilities", "Power - Transmission", "Power Distribution",
                     "Power Trading"), "band.power_and_utilities"),
    **dict.fromkeys(("Telecom - Cellular & Fixed line services", "Telecom - Infrastructure", "Other Telecom Services"), "band.telecom"),
    "Airline": "band.airlines", "Healthcare Service Provider": "band.diagnostics_and_healthcare_services",
    **dict.fromkeys(("Asset Management Company", "Depositories, Clearing Houses and Other Intermediaries",
                     "Exchange and Data Platform", "Ratings"), "band.exchanges_depositories_amcs_and_ratings"),
    **dict.fromkeys(("Diversified Retail", "E-Retail/ E-Commerce", "Pharmacy Retail"), "band.retail"),
}


@lru_cache(maxsize=1)
def _load() -> dict:
    data = json.loads(_FILE.read_text(encoding="utf-8"))
    data["by_id"] = {f["id"]: f for f in data["frameworks"]}
    return data


def version() -> str:
    return _load()["version"]


def source() -> str:
    return _load()["source"]


def all_frameworks() -> list[dict]:
    return _load()["frameworks"]


def get(framework_id: str) -> dict | None:
    return _load()["by_id"].get(framework_id)


def models() -> dict[str, str]:
    """{id: name} of the business models a person can choose."""
    return {f["id"]: f["name"] for f in all_frameworks() if f["type"] == "business_model"}
