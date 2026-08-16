
import os
import re
import time
import math
import base64
from typing import Optional

import httpx
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Live Grocery Meal Planner",
    page_icon="🛒",
    layout="wide",
)

# ----------------------------
# Secrets / configuration
# ----------------------------

def get_secret(name: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(name, default)).strip()
    except Exception:
        return os.getenv(name, default).strip()

KROGER_CLIENT_ID = get_secret("KROGER_CLIENT_ID")
KROGER_CLIENT_SECRET = get_secret("KROGER_CLIENT_SECRET")
USDA_API_KEY = get_secret("USDA_API_KEY", "DEMO_KEY")

KROGER_TOKEN_URL = "https://api.kroger.com/v1/connect/oauth2/token"
KROGER_API = "https://api.kroger.com/v1"
USDA_API = "https://api.nal.usda.gov/fdc/v1"

# ----------------------------
# Session defaults
# ----------------------------

for key, value in {
    "token": None,
    "token_expires_at": 0,
    "stores": [],
    "plan": None,
    "checked_items": {},
}.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ----------------------------
# Recipe templates
# ----------------------------

RECIPES = [
    {
        "id": "oats_banana",
        "name": "Banana Peanut Butter Oats",
        "meal_type": "breakfast",
        "diet": ["omnivore","no_beef_pork","vegetarian","vegan","pescatarian"],
        "ingredients": [
            {"query":"old fashioned oats", "label":"Old-fashioned oats", "amount":2, "unit":"oz"},
            {"query":"banana", "label":"Banana", "amount":1, "unit":"count"},
            {"query":"peanut butter", "label":"Peanut butter", "amount":1, "unit":"oz"},
            {"query":"milk", "label":"Milk", "amount":8, "unit":"fl oz", "vegan_query":"unsweetened almond milk"},
        ]
    },
    {
        "id": "egg_wrap",
        "name": "Egg Spinach Wrap",
        "meal_type": "breakfast",
        "diet": ["omnivore","no_beef_pork","vegetarian","pescatarian"],
        "ingredients": [
            {"query":"large eggs", "label":"Eggs", "amount":2, "unit":"count"},
            {"query":"whole wheat tortillas", "label":"Whole-wheat tortilla", "amount":1, "unit":"count"},
            {"query":"baby spinach", "label":"Spinach", "amount":1, "unit":"oz"},
            {"query":"shredded cheese", "label":"Shredded cheese", "amount":1, "unit":"oz"},
        ]
    },
    {
        "id": "yogurt_bowl",
        "name": "Greek Yogurt Berry Bowl",
        "meal_type": "breakfast",
        "diet": ["omnivore","no_beef_pork","vegetarian","pescatarian"],
        "ingredients": [
            {"query":"plain greek yogurt", "label":"Greek yogurt", "amount":8, "unit":"oz"},
            {"query":"frozen berries", "label":"Frozen berries", "amount":4, "unit":"oz"},
            {"query":"old fashioned oats", "label":"Oats", "amount":1, "unit":"oz"},
        ]
    },
    {
        "id": "chicken_rice",
        "name": "Chicken Rice Vegetable Bowl",
        "meal_type": "main",
        "diet": ["omnivore","no_beef_pork"],
        "ingredients": [
            {"query":"boneless skinless chicken breast", "label":"Chicken breast", "amount":6, "unit":"oz"},
            {"query":"long grain rice", "label":"Rice", "amount":3, "unit":"oz"},
            {"query":"frozen mixed vegetables", "label":"Mixed vegetables", "amount":5, "unit":"oz"},
        ]
    },
    {
        "id": "chicken_curry",
        "name": "Chicken Curry & Rice",
        "meal_type": "main",
        "diet": ["omnivore","no_beef_pork"],
        "ingredients": [
            {"query":"boneless skinless chicken breast", "label":"Chicken breast", "amount":6, "unit":"oz"},
            {"query":"long grain rice", "label":"Rice", "amount":3, "unit":"oz"},
            {"query":"yellow onion", "label":"Onion", "amount":0.4, "unit":"count"},
            {"query":"roma tomato", "label":"Tomato", "amount":0.7, "unit":"count"},
            {"query":"curry powder", "label":"Curry powder", "amount":0.3, "unit":"oz"},
        ]
    },
    {
        "id": "tofu_rice",
        "name": "Tofu Stir-Fry Rice Bowl",
        "meal_type": "main",
        "diet": ["omnivore","no_beef_pork","vegetarian","vegan","pescatarian"],
        "ingredients": [
            {"query":"extra firm tofu", "label":"Extra-firm tofu", "amount":7, "unit":"oz"},
            {"query":"long grain rice", "label":"Rice", "amount":3, "unit":"oz"},
            {"query":"frozen mixed vegetables", "label":"Mixed vegetables", "amount":5, "unit":"oz"},
            {"query":"soy sauce", "label":"Soy sauce", "amount":0.5, "unit":"fl oz"},
        ]
    },
    {
        "id": "lentil_dal",
        "name": "Lentil Dal & Rice",
        "meal_type": "main",
        "diet": ["omnivore","no_beef_pork","vegetarian","vegan","pescatarian"],
        "ingredients": [
            {"query":"dry lentils", "label":"Dry lentils", "amount":3, "unit":"oz"},
            {"query":"long grain rice", "label":"Rice", "amount":3, "unit":"oz"},
            {"query":"yellow onion", "label":"Onion", "amount":0.35, "unit":"count"},
            {"query":"roma tomato", "label":"Tomato", "amount":0.7, "unit":"count"},
            {"query":"curry powder", "label":"Curry powder", "amount":0.3, "unit":"oz"},
        ]
    },
    {
        "id": "chickpea_curry",
        "name": "Chickpea Spinach Curry & Rice",
        "meal_type": "main",
        "diet": ["omnivore","no_beef_pork","vegetarian","vegan","pescatarian"],
        "ingredients": [
            {"query":"canned chickpeas", "label":"Chickpeas", "amount":7, "unit":"oz"},
            {"query":"long grain rice", "label":"Rice", "amount":3, "unit":"oz"},
            {"query":"baby spinach", "label":"Spinach", "amount":2, "unit":"oz"},
            {"query":"roma tomato", "label":"Tomato", "amount":0.7, "unit":"count"},
            {"query":"curry powder", "label":"Curry powder", "amount":0.3, "unit":"oz"},
        ]
    },
    {
        "id": "tuna_rice",
        "name": "Tuna Rice Bowl",
        "meal_type": "main",
        "diet": ["omnivore","no_beef_pork","pescatarian"],
        "ingredients": [
            {"query":"canned tuna in water", "label":"Canned tuna", "amount":1, "unit":"count"},
            {"query":"long grain rice", "label":"Rice", "amount":3, "unit":"oz"},
            {"query":"cucumber", "label":"Cucumber", "amount":0.5, "unit":"count"},
            {"query":"carrots", "label":"Carrot", "amount":2, "unit":"oz"},
        ]
    },
    {
        "id": "blackbean_bowl",
        "name": "Black Bean Burrito Bowl",
        "meal_type": "main",
        "diet": ["omnivore","no_beef_pork","vegetarian","vegan","pescatarian"],
        "ingredients": [
            {"query":"canned black beans", "label":"Black beans", "amount":7, "unit":"oz"},
            {"query":"long grain rice", "label":"Rice", "amount":3, "unit":"oz"},
            {"query":"salsa", "label":"Salsa", "amount":2, "unit":"oz"},
            {"query":"baby spinach", "label":"Spinach", "amount":1, "unit":"oz"},
        ]
    },
    {
        "id": "apple_pb",
        "name": "Apple + Peanut Butter",
        "meal_type": "snack",
        "diet": ["omnivore","no_beef_pork","vegetarian","vegan","pescatarian"],
        "ingredients": [
            {"query":"apple", "label":"Apple", "amount":1, "unit":"count"},
            {"query":"peanut butter", "label":"Peanut butter", "amount":1, "unit":"oz"},
        ]
    },
    {
        "id": "boiled_eggs",
        "name": "2 Boiled Eggs",
        "meal_type": "snack",
        "diet": ["omnivore","no_beef_pork","vegetarian","pescatarian"],
        "ingredients": [
            {"query":"large eggs", "label":"Eggs", "amount":2, "unit":"count"},
        ]
    },
]

USDA_FALLBACK_SEARCH = {
    "old fashioned oats": "oats",
    "banana":"banana raw",
    "peanut butter":"peanut butter smooth",
    "milk":"milk 2%",
    "unsweetened almond milk":"almond milk unsweetened",
    "large eggs":"egg whole raw",
    "whole wheat tortillas":"tortilla whole wheat",
    "baby spinach":"spinach raw",
    "shredded cheese":"cheddar cheese",
    "plain greek yogurt":"greek yogurt plain",
    "frozen berries":"mixed berries",
    "boneless skinless chicken breast":"chicken breast raw",
    "long grain rice":"rice white long grain dry",
    "frozen mixed vegetables":"mixed vegetables frozen",
    "yellow onion":"onion raw",
    "roma tomato":"tomato red raw",
    "curry powder":"curry powder",
    "extra firm tofu":"tofu firm",
    "soy sauce":"soy sauce",
    "dry lentils":"lentils raw",
    "canned chickpeas":"chickpeas canned",
    "canned tuna in water":"tuna canned water",
    "cucumber":"cucumber raw",
    "carrots":"carrots raw",
    "canned black beans":"black beans canned",
    "salsa":"salsa",
    "apple":"apple raw",
}

# ----------------------------
# API helpers
# ----------------------------

def kroger_token():
    if not KROGER_CLIENT_ID or not KROGER_CLIENT_SECRET:
        raise RuntimeError(
            "Kroger credentials are missing. Add KROGER_CLIENT_ID and KROGER_CLIENT_SECRET in Streamlit Secrets."
        )

    if st.session_state.token and time.time() < st.session_state.token_expires_at - 60:
        return st.session_state.token

    basic = base64.b64encode(
        f"{KROGER_CLIENT_ID}:{KROGER_CLIENT_SECRET}".encode()
    ).decode()

    r = httpx.post(
        KROGER_TOKEN_URL,
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "client_credentials",
            "scope": "product.compact",
        },
        timeout=25,
    )
    r.raise_for_status()
    data = r.json()

    st.session_state.token = data["access_token"]
    st.session_state.token_expires_at = time.time() + int(data.get("expires_in", 1800))
    return st.session_state.token

def kroger_get(path: str, params: dict):
    token = kroger_token()
    r = httpx.get(
        f"{KROGER_API}{path}",
        params=params,
        headers={"Authorization": f"Bearer {token}", "Accept":"application/json"},
        timeout=25,
    )
    r.raise_for_status()
    return r.json()

def extract_price(product: dict) -> Optional[float]:
    for item in product.get("items", []) or []:
        price = item.get("price") or {}
        promo = price.get("promo")
        regular = price.get("regular")
        value = promo if isinstance(promo, (int,float)) and promo > 0 else regular
        if isinstance(value, (int,float)) and value > 0:
            return float(value)
    return None

def extract_size(product: dict) -> str:
    for item in product.get("items", []) or []:
        if item.get("size"):
            return str(item["size"])
    return ""

def parse_package_size(size: str, desired_unit: str) -> Optional[float]:
    s = (size or "").upper().strip()

    if desired_unit == "count":
        m = re.search(r"(\d+(?:\.\d+)?)\s*(CT|COUNT|EA|EACH)\b", s)
        if m: return float(m.group(1))
        if "DOZEN" in s: return 12.0
        m = re.search(r"\b(\d+)\s*PACK\b", s)
        if m: return float(m.group(1))
        return 1.0

    if desired_unit == "fl oz":
        m = re.search(r"(\d+(?:\.\d+)?)\s*FL\s*OZ", s)
        if m: return float(m.group(1))
        m = re.search(r"(\d+(?:\.\d+)?)\s*QT", s)
        if m: return float(m.group(1))*32
        m = re.search(r"(\d+(?:\.\d+)?)\s*GAL", s)
        if m: return float(m.group(1))*128
        m = re.search(r"(\d+(?:\.\d+)?)\s*ML", s)
        if m: return float(m.group(1))*0.033814
        m = re.search(r"(\d+(?:\.\d+)?)\s*L\b", s)
        if m: return float(m.group(1))*33.814

    if desired_unit == "oz":
        m = re.search(r"(\d+(?:\.\d+)?)\s*OZ\b", s)
        if m and "FL OZ" not in s: return float(m.group(1))
        m = re.search(r"(\d+(?:\.\d+)?)\s*LB\b", s)
        if m: return float(m.group(1))*16
        m = re.search(r"(\d+(?:\.\d+)?)\s*G\b", s)
        if m: return float(m.group(1))*0.035274
        m = re.search(r"(\d+(?:\.\d+)?)\s*KG\b", s)
        if m: return float(m.group(1))*35.274

    return None

@st.cache_data(ttl=900, show_spinner=False)
def search_best_product(query: str, location_id: str, desired_unit: str):
    data = kroger_get(
        "/products",
        {
            "filter.term": query,
            "filter.locationId": location_id,
            "filter.limit": 10,
        },
    )
    candidates = []
    for p in data.get("data", []) or []:
        price = extract_price(p)
        if price is None:
            continue
        size = extract_size(p)
        capacity = parse_package_size(size, desired_unit)
        unit_cost = price / capacity if capacity and capacity > 0 else price * 10
        candidates.append({
            "upc": p.get("upc"),
            "description": p.get("description") or query,
            "brand": p.get("brand") or "",
            "price": price,
            "size": size,
            "capacity": capacity,
            "unit": desired_unit,
            "unit_cost": unit_cost,
        })
    if not candidates:
        raise LookupError(f"No live priced product found for '{query}' at this store.")
    candidates.sort(key=lambda x: x["unit_cost"])
    return candidates[0]

@st.cache_data(ttl=86400, show_spinner=False)
def usda_nutrition(query: str):
    q = USDA_FALLBACK_SEARCH.get(query, query)
    r = httpx.get(
        f"{USDA_API}/foods/search",
        params={"api_key": USDA_API_KEY, "query": q, "pageSize": 5},
        timeout=25,
    )
    if r.status_code >= 400:
        return {"calories_per_100g": None, "protein_per_100g": None, "source":"Unavailable"}

    foods = r.json().get("foods", []) or []
    if not foods:
        return {"calories_per_100g": None, "protein_per_100g": None, "source":"Unavailable"}

    foods.sort(key=lambda f: 0 if f.get("dataType") in ("Foundation","SR Legacy","Survey (FNDDS)") else 1)
    f = foods[0]
    calories = None
    protein = None

    for n in f.get("foodNutrients", []) or []:
        name = (n.get("nutrientName") or "").lower()
        unit = (n.get("unitName") or "").upper()
        value = n.get("value")
        if value is None:
            continue
        if "energy" in name and unit == "KCAL" and calories is None:
            calories = float(value)
        if name == "protein" and protein is None:
            protein = float(value)

    return {
        "calories_per_100g": calories,
        "protein_per_100g": protein,
        "source": f"USDA FoodData Central · {f.get('description','')}",
    }

def unit_to_grams(amount: float, unit: str, query: str) -> Optional[float]:
    if unit == "oz": return amount * 28.3495
    if unit == "fl oz": return amount * 29.5735
    if unit == "count":
        conventional = {
            "banana":118, "apple":182, "large eggs":50,
            "yellow onion":110, "roma tomato":62, "cucumber":300,
            "canned tuna in water":142
        }
        return amount * conventional.get(query, 100)
    return None

def recipe_nutrition(recipe: dict, diet: str):
    cal = 0.0
    protein = 0.0
    complete = True

    for ing in recipe["ingredients"]:
        query = ing.get("vegan_query") if diet == "vegan" and ing.get("vegan_query") else ing["query"]
        n = usda_nutrition(query)
        grams = unit_to_grams(ing["amount"], ing["unit"], query)
        if grams is None or n["calories_per_100g"] is None or n["protein_per_100g"] is None:
            complete = False
            continue
        cal += n["calories_per_100g"] * grams / 100
        protein += n["protein_per_100g"] * grams / 100

    return {
        "calories": round(cal) if complete else None,
        "protein": round(protein,1) if complete else None,
        "complete": complete,
    }

def blocked_by_restrictions(recipe: dict, restrictions: str, day_index: int):
    t = (restrictions or "").lower()
    hay = (recipe["name"] + " " + " ".join(i["label"]+" "+i["query"] for i in recipe["ingredients"])).lower()

    tokens = [
        "bell pepper","mushroom","peanut","egg","dairy","milk","cheese",
        "tofu","tuna","fish","chickpea","lentil","gluten"
    ]
    for token in tokens:
        if f"no {token}" in t and token in hay:
            return True

    if day_index == 3 and ("thursday vegetarian" in t or "vegetarian on thursday" in t):
        if "vegetarian" not in recipe["diet"]:
            return True

    return False

def eligible_recipes(meal_type: str, diet: str, restrictions: str, day_index: int):
    out = []
    for r in RECIPES:
        if r["meal_type"] != meal_type:
            continue
        if diet not in r["diet"]:
            continue
        if blocked_by_restrictions(r, restrictions, day_index):
            continue
        out.append(r)
    return out

def price_recipe(recipe: dict, location_id: str, diet: str):
    total = 0.0
    products = []
    for ing in recipe["ingredients"]:
        query = ing.get("vegan_query") if diet == "vegan" and ing.get("vegan_query") else ing["query"]
        product = search_best_product(query, location_id, ing["unit"])
        capacity = product["capacity"]
        fraction = (ing["amount"] / capacity) if capacity and capacity > 0 else 1.0
        total += product["price"] * fraction
        products.append({
            **product,
            "query": query,
            "label": ing["label"],
            "serving_amount": ing["amount"],
            "serving_unit": ing["unit"],
        })
    return round(total,2), products

def build_plan(location_id, store_name, budget, daily_calories, daily_protein, deficit, diet, restrictions, meals_per_day, variety):
    catalog = {}

    for r in [x for x in RECIPES if diet in x["diet"]]:
        try:
            cost, products = price_recipe(r, location_id, diet)
            nutrition = recipe_nutrition(r, diet)
            catalog[r["id"]] = {**r, "serving_cost":cost, "products":products, "nutrition":nutrition}
        except Exception:
            continue

    if not catalog:
        raise RuntimeError("Could not find enough live-priced products at this store.")

    days = []
    usage = {}

    for day in range(7):
        types = ["main","main"] if meals_per_day == 2 else ["breakfast","main","main"]
        if meals_per_day == 4:
            types.append("snack")

        day_meals = []

        for meal_type in types:
            candidates = []
            for r in eligible_recipes(meal_type, diet, restrictions, day):
                c = catalog.get(r["id"])
                if not c:
                    continue

                score = c["serving_cost"]
                used = usage.get(r["id"],0)

                if variety == "low":
                    score -= min(used,3)*1.2
                elif variety == "high":
                    score += used*2.0
                else:
                    score += used*0.4

                prot = c["nutrition"].get("protein")
                if prot:
                    score -= min(prot/25,2)*0.3

                candidates.append((score,c))

            if not candidates:
                continue

            candidates.sort(key=lambda x:x[0])
            chosen = candidates[0][1]
            usage[chosen["id"]] = usage.get(chosen["id"],0)+1
            day_meals.append(chosen)

        days.append(day_meals)

    grocery = {}

    for meals in days:
        for meal in meals:
            for prod in meal["products"]:
                key = prod["upc"] or f"{prod['query']}::{prod['description']}"
                row = grocery.setdefault(key, {
                    "upc": prod["upc"],
                    "description": prod["description"],
                    "brand": prod["brand"],
                    "price": prod["price"],
                    "size": prod["size"],
                    "capacity": prod["capacity"],
                    "unit": prod["unit"],
                    "needed": 0.0,
                    "query": prod["query"],
                })
                row["needed"] += prod["serving_amount"]

    total = 0.0
    grocery_rows = []

    for row in grocery.values():
        capacity = row["capacity"]
        packs = math.ceil(row["needed"]/capacity) if capacity and capacity > 0 else 1
        line_total = round(packs*row["price"],2)
        total += line_total

        grocery_rows.append({
            **row,
            "packs": packs,
            "line_total": line_total,
            "needed": round(row["needed"],2),
        })

    grocery_rows.sort(key=lambda x:x["description"].lower())

    day_rows = []
    cal_values = []
    protein_values = []
    nutrition_complete = True

    for i, meals in enumerate(days):
        cals = [m["nutrition"]["calories"] for m in meals]
        prots = [m["nutrition"]["protein"] for m in meals]

        if any(v is None for v in cals+prots):
            nutrition_complete = False
            day_cal = None
            day_prot = None
        else:
            day_cal = round(sum(cals))
            day_prot = round(sum(prots),1)
            cal_values.append(day_cal)
            protein_values.append(day_prot)

        day_rows.append({
            "day": ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"][i],
            "meals": [
                {
                    "name": m["name"],
                    "serving_cost": m["serving_cost"],
                    "calories": m["nutrition"]["calories"],
                    "protein": m["nutrition"]["protein"],
                }
                for m in meals
            ],
            "calories": day_cal,
            "protein": day_prot,
        })

    return {
        "store_name": store_name,
        "budget": budget,
        "cart_total": round(total,2),
        "budget_remaining": round(budget-total,2),
        "daily_target_calories": daily_calories,
        "daily_target_protein": daily_protein,
        "deficit_goal": deficit,
        "nutrition_complete": nutrition_complete,
        "average_calories": round(sum(cal_values)/len(cal_values)) if cal_values else None,
        "average_protein": round(sum(protein_values)/len(protein_values),1) if protein_values else None,
        "days": day_rows,
        "shopping_list": grocery_rows,
    }

# ----------------------------
# UI
# ----------------------------

st.title("🛒 Live Grocery Meal Planner")
st.caption("Pick a nearby Kroger-family store, set your budget and nutrition targets, and build a weekly plan from live store prices.")

with st.sidebar:
    st.header("Your settings")

    zip_code = st.text_input("ZIP code", placeholder="89501")

    if st.button("Find nearby stores", use_container_width=True):
        if not zip_code.strip():
            st.warning("Enter a ZIP code first.")
        else:
            try:
                with st.spinner("Loading live stores..."):
                    data = kroger_get(
                        "/locations",
                        {
                            "filter.zipCode.near": zip_code.strip(),
                            "filter.limit": 20,
                        },
                    )
                stores = []
                for s in data.get("data", []) or []:
                    addr = s.get("address") or {}
                    stores.append({
                        "location_id": s.get("locationId"),
                        "name": s.get("name") or s.get("chain") or "Kroger-family store",
                        "chain": s.get("chain") or "",
                        "address": ", ".join(x for x in [
                            addr.get("addressLine1"),
                            addr.get("city"),
                            addr.get("state"),
                            addr.get("zipCode"),
                        ] if x),
                    })
                st.session_state.stores = stores
                if not stores:
                    st.warning("No Kroger-family stores found near that ZIP.")
            except Exception as e:
                st.error(str(e))

    store_options = {}
    for s in st.session_state.stores:
        label = f"{s['name']} — {s['address']}"
        store_options[label] = s

    if store_options:
        selected_store_label = st.selectbox("Store", list(store_options.keys()))
        selected_store = store_options[selected_store_label]
    else:
        selected_store = None
        st.selectbox("Store", ["Search by ZIP first"], disabled=True)

    budget = st.number_input("Weekly budget ($)", min_value=20.0, value=80.0, step=5.0)
    daily_calories = st.number_input("Daily calorie target", min_value=900, max_value=6000, value=1800, step=50)
    daily_protein = st.number_input("Protein target (g/day)", min_value=20, max_value=400, value=120, step=5)
    deficit = st.number_input("Deficit goal (kcal/day)", min_value=0, max_value=2000, value=500, step=50)

    diet = st.selectbox(
        "Diet",
        ["omnivore","no_beef_pork","vegetarian","vegan","pescatarian"],
        format_func=lambda x: {
            "omnivore":"Omnivore",
            "no_beef_pork":"No beef or pork",
            "vegetarian":"Vegetarian",
            "vegan":"Vegan",
            "pescatarian":"Pescatarian",
        }[x]
    )

    meals_per_day = st.selectbox("Meals per day", [2,3,4], index=1, format_func=lambda x: "3 meals + snack" if x==4 else f"{x} meals")
    variety = st.selectbox("Variety", ["low","medium","high"], index=1, format_func=lambda x: {"low":"Low / cheapest","medium":"Medium","high":"High"}[x])
    restrictions = st.text_area("Restrictions / dislikes", placeholder="No bell peppers, Thursday vegetarian, no mushrooms...")

    generate_clicked = st.button("Generate from live prices", type="primary", use_container_width=True)

    st.divider()
    st.caption("Prices: Kroger Products API · Nutrition: USDA FoodData Central")

if generate_clicked:
    if not selected_store:
        st.warning("Find and select a store first.")
    else:
        try:
            with st.spinner("Searching live products, package sizes, prices, and USDA nutrition..."):
                plan = build_plan(
                    selected_store["location_id"],
                    f"{selected_store['name']} — {selected_store['address']}",
                    float(budget),
                    int(daily_calories),
                    int(daily_protein),
                    int(deficit),
                    diet,
                    restrictions,
                    int(meals_per_day),
                    variety,
                )
            st.session_state.plan = plan
            st.session_state.checked_items = {}
        except Exception as e:
            st.error(str(e))

plan = st.session_state.plan

if not plan:
    st.info("Use the sidebar to choose a ZIP/store and generate your first live plan.")
    st.stop()

c1,c2,c3,c4 = st.columns(4)
c1.metric("Weekly budget", f"${plan['budget']:.2f}")
c2.metric("Live cart", f"${plan['cart_total']:.2f}")
c3.metric("Remaining", f"${plan['budget_remaining']:.2f}")
c4.metric("Avg calories/day", plan["average_calories"] if plan["average_calories"] is not None else "Unavailable")

if plan["budget_remaining"] >= 0:
    st.success(
        f"Fits the current live-price cart with ${plan['budget_remaining']:.2f} remaining."
        + (f" Average protein: {plan['average_protein']} g/day." if plan["average_protein"] is not None else "")
    )
else:
    st.error(f"The current live-price cart is ${abs(plan['budget_remaining']):.2f} over budget.")

if plan["average_calories"] is not None:
    target_gap = plan["average_calories"] - plan["daily_target_calories"]
    if abs(target_gap) > 200:
        st.warning(
            f"Average plan calories are {plan['average_calories']} kcal/day versus your {plan['daily_target_calories']} kcal target. "
            "Treat the current version as a grocery optimizer first; portion-level calorie optimization can be tightened next."
        )

tab1, tab2, tab3 = st.tabs(["7-day plan", "Shopping list", "Planner details"])

with tab1:
    cols = st.columns(2)
    for i, day in enumerate(plan["days"]):
        with cols[i % 2]:
            with st.container(border=True):
                st.subheader(day["day"])
                for meal in day["meals"]:
                    st.markdown(f"**{meal['name']}**")
                    detail = [f"${meal['serving_cost']:.2f}/serving"]
                    if meal["calories"] is not None:
                        detail.append(f"{meal['calories']} kcal")
                    if meal["protein"] is not None:
                        detail.append(f"{meal['protein']} g protein")
                    st.caption(" · ".join(detail))
                if day["calories"] is not None:
                    st.markdown(f"**Daily total:** {day['calories']} kcal · {day['protein']} g protein")

with tab2:
    st.caption("These are the actual live-priced products selected from the chosen store catalog.")
    shopping_rows = []

    for item in plan["shopping_list"]:
        key = item["upc"] or item["description"]

        checked = st.checkbox(
            f"{item['packs']}× {item['description']} — ${item['line_total']:.2f}",
            value=st.session_state.checked_items.get(key, False),
            key=f"shop_{key}",
        )
        st.session_state.checked_items[key] = checked

        shopping_rows.append({
            "Buy": item["packs"],
            "Product": item["description"],
            "Brand": item["brand"],
            "Package size": item["size"] or "Unavailable",
            "Live unit price": item["price"],
            "Line total": item["line_total"],
        })

    df = pd.DataFrame(shopping_rows)
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Live unit price": st.column_config.NumberColumn(format="$%.2f"),
            "Line total": st.column_config.NumberColumn(format="$%.2f"),
        },
    )

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download shopping list CSV",
        data=csv,
        file_name="live-shopping-list.csv",
        mime="text/csv",
        use_container_width=True,
    )

with tab3:
    st.markdown(f"**Store:** {plan['store_name']}")
    st.markdown("**Price source:** Kroger Products API, location-specific")
    st.markdown("**Nutrition source:** USDA FoodData Central")
    st.markdown(f"**Daily calorie target:** {plan['daily_target_calories']}")
    st.markdown(f"**Daily protein target:** {plan['daily_target_protein']} g")
    st.markdown(f"**Deficit goal you entered:** {plan['deficit_goal']} kcal/day")
    st.info(
        "The app does not calculate your maintenance calories from personal health data. "
        "It treats your calorie target and deficit goal as inputs you already chose."
    )
    st.warning(
        "Retailers can change prices/promotions at any time, so checkout can differ after the plan is generated. "
        "If Kroger does not return a live price for an ingredient, the app skips recipes requiring that ingredient rather than inventing a price."
    )
