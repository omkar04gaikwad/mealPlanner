# Streamlit Live Grocery Meal Planner

This version is designed specifically for **Streamlit Community Cloud**, so you can host it and use it directly from your phone.

## What it does

- Search nearby Kroger-family stores by ZIP code.
- Select the exact physical store/location.
- Enter:
  - weekly grocery budget
  - daily calorie target
  - protein target
  - deficit goal
  - diet
  - restrictions/dislikes
  - meals per day
  - desired variety
- Fetch live store-specific product prices.
- Fetch USDA FoodData Central nutrition.
- Generate a 7-day meal plan.
- Consolidate the week into actual products and package counts.
- Show the live cart total and budget remaining.
- Give you a phone-friendly shopping checklist.
- Download the shopping list as CSV.

## Live data

### Grocery prices

The app uses Kroger's official API. Product searches include the selected `locationId`, so prices are associated with that selected Kroger-family store.

No estimated grocery prices are used.

If a required ingredient has no live-priced product in the selected store's API response, recipes requiring it are skipped.

### Nutrition

Nutrition comes from USDA FoodData Central. If nutrition cannot be resolved, the app shows it as unavailable instead of fabricating values.

## Deploy to Streamlit Community Cloud

1. Create a GitHub repository.
2. Upload:
   - `app.py`
   - `requirements.txt`
3. Go to Streamlit Community Cloud and create a new app from that repo.
4. Set the entry file to:

   `app.py`

5. In your Streamlit app settings, open **Secrets**.
6. Paste:

```toml
KROGER_CLIENT_ID = "YOUR_KROGER_CLIENT_ID"
KROGER_CLIENT_SECRET = "YOUR_KROGER_CLIENT_SECRET"
USDA_API_KEY = "YOUR_USDA_KEY"
```

7. Deploy.

You will receive a normal HTTPS URL that you can open on your Samsung/Android phone.

## Kroger credentials

Create an application in the Kroger Developer portal and obtain a client ID and client secret.

Never paste your client secret directly into `app.py` or commit it to GitHub.

## USDA key

USDA FoodData Central uses a data.gov API key. `DEMO_KEY` may be used for light testing, but its rate limits are lower.

## Important limitation

The current retailer provider is Kroger/Kroger-family locations returned by Kroger's official API.

Walmart, Aldi, Whole Foods, Instacart, etc. require their own authorized APIs/provider integrations. The application is structured so additional providers can be added later rather than scraping retailer websites.

## Local test

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the local Streamlit URL.
