# Shopify Brand Insights API

This FastAPI application fetches and organizes insights from a given Shopify store URL, returning structured brand data as JSON.

## Features
- Fetches product catalog, hero products, privacy policy, return/refund policies, FAQs, social handles, contact details, brand text, and important links from Shopify stores.
- Exposes a `/brand-insights` endpoint that accepts a `website_url` query parameter.
- Returns structured JSON or appropriate error codes (401, 500).
- **LLM-powered improvement**: If `raw=false` is passed, the API will use OpenAI GPT to summarize the brand description and FAQs for more readable output.

## Requirements
- Python 3.8+
- FastAPI
- httpx
- beautifulsoup4
- openai (for LLM improvement, optional)

## Setup
1. Install dependencies:
   ```sh
   pip install fastapi uvicorn httpx beautifulsoup4 openai
   ```
2. (Optional) Set your OpenAI API key as an environment variable for LLM features:
   ```sh
   set OPENAI_API_KEY=sk-...   # Windows
   export OPENAI_API_KEY=sk-... # Linux/macOS
   ```
3. Run the server:
   ```sh
   uvicorn main:app --reload
   ```

## Usage
Send a GET request to `/brand-insights?website_url=<shopify_store_url>&raw=true` for raw data, or `raw=false` for LLM-improved data.

## Notes
- The API does not use the official Shopify API, only public web scraping.
- LLM improvement requires an OpenAI API key and internet access.

 

run on powershell : Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
then on terminal run : .\deepsolv\Scripts\Activate

/brand-insights?website_url=https://memy.co.in/&raw=false
