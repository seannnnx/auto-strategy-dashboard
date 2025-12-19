import streamlit as st
import requests
import feedparser
import yfinance as yf
import pandas as pd
from datetime import datetime

# --- Configuration & Setup ---
st.set_page_config(
    page_title="Auto Strategy Dashboard",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS for clean cards and layout
st.markdown("""
<style>
    .report-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        margin-bottom: 15px;
        border-left: 5px solid #ff4b4b;
    }
    .report-title {
        font-size: 18px;
        font-weight: bold;
        color: #0e1117;
        margin-bottom: 5px;
    }
    .report-snippet {
        font-size: 14px;
        color: #555;
        margin-bottom: 10px;
    }
    .report-link {
        font-size: 14px;
        color: #ff4b4b;
        text-decoration: none;
    }
    .news-headline {
        font-size: 16px;
        margin-bottom: 8px;
    }
    .block-container {
        padding-top: 2rem;
    }
</style>
""", unsafe_allow_html=True)

# --- Helper Functions ---



def get_strategic_reports():
    """Fetches reports from Google Custom Search API."""
    api_key = st.secrets.get("GOOGLE_API_KEY")
    cse_id = st.secrets.get("GOOGLE_CSE_ID")
    
    if not api_key or not cse_id:
        return None, "API Keys not found. Please configure GOOGLE_API_KEY and GOOGLE_CSE_ID in .streamlit/secrets.toml"

    # Embed site filters in the query itself (more reliable than siteSearch param)
    query = "automotive industry trends 2025 (site:mckinsey.com OR site:bcg.com OR site:deloitte.com)"
    url = "https://www.googleapis.com/customsearch/v1"
    
    params = {
        'key': api_key,
        'cx': cse_id,
        'q': query,
        'num': 10  # Increased to 10 to support "Load More"
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        results = response.json().get('items', [])
        print(f"DEBUG: Found {len(results)} strategic reports.")
        return results, None
    except Exception as e:
        return None, str(e)

def get_news_feed():
    """Fetches text RSS feeds, using headers to mimic a browser."""
    feeds_data = []
    
    # List of RSS URLs to try
    # Using Google News RSS as reliable fallbacks for specific sites
    rss_sources = [
        {"source": "Automotive News Europe", "url": "https://news.google.com/rss/search?q=site:europe.autonews.com&hl=en-US&gl=US&ceid=US:en"},
        {"source": "L'Argus", "url": "https://news.google.com/rss/search?q=site:largus.fr&hl=fr&gl=FR&ceid=FR:fr"},
        {"source": "Les Echos Auto", "url": "https://news.google.com/rss/search?q=site:lesechos.fr+automobile&hl=fr&gl=FR&ceid=FR:fr"},
        {"source": "Financial Times", "url": "https://www.ft.com/automobiles?format=rss"},
        {"source": "Reuters", "url": "https://www.reutersagency.com/feed/?best-topics=automotive-and-transportation&post_type=best"}
    ]
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    for src in rss_sources:
        try:
            # First fetch with requests to handle headers/redirects better than feedparser alone
            response = requests.get(src['url'], headers=headers, timeout=5)
            if response.status_code == 200:
                feed = feedparser.parse(response.content)
                if feed.entries:
                    # Limit to 3 items per source
                    for entry in feed.entries[:3]: 
                        # Google News often puts source in title like "Headline - Source", let's clean it up roughly
                        title = entry.title
                        if " - " in title:
                            # Heuristic: split by last dash if it looks like a source suffix
                            # But be careful not to cut real titles. Google usually does "Title - SourceName"
                            parts = title.rsplit(" - ", 1)
                            if len(parts) == 2 and len(parts[1]) < 20: # Assuming source name is short
                                title = parts[0]

                        feeds_data.append({
                            'source': src['source'],
                            'title': title,
                            'link': entry.link
                        })
        except Exception as e:
            # Just skip if one fails
            print(f"Failed to fetch {src['source']}: {e}")
            continue
            
    return feeds_data

def get_market_data():
    """Fetches market data for TSLA, CARZ, LIT, CL=F."""
    tickers = ["SLX", "CARZ", "LIT", "CL=F"]
    data = {}
    
    try:
        for ticker in tickers:
            ticker_obj = yf.Ticker(ticker)
            # Fast info retrieval
            info = ticker_obj.fast_info
            # Get history for sparkline or change calculation if needed
            hist = ticker_obj.history(period="30d")
            
            last_price = 0.0
            change = 0.0
            
            if not hist.empty:
                last_price = hist['Close'].iloc[-1]
                prev_price = hist['Close'].iloc[-2] if len(hist) > 1 else last_price
                change = ((last_price - prev_price) / prev_price) * 100
            
            data[ticker] = {
                'price': last_price,
                'change': change,
                'hist': hist['Close']
            }
    except Exception as e:
        st.error(f"Error fetching market data: {e}")
        
    return data

# --- Layout ---

st.title("Chun-Yang's Automotive Strategic Intelligence")

st.divider()

# Section 1: Global News Feed
st.header("1. Global News Feed")

news_items = get_news_feed()
if news_items:
    for item in news_items:
        st.markdown(f"**{item['source']}**: [{item['title']}]({item['link']})")
else:
    st.info("No news feeds available at the moment.")

st.divider()

# Section 2: Market Watch
st.header("2. Market Watch")
st.caption("Real-time data for Key Stocks, ETFs, and Commodities")

market_data = get_market_data()

if market_data:
    m_cols = st.columns(4)
    
    # Display order: SLX, CARZ, LIT, Crude Oil
    display_order = ["SLX", "CARZ", "LIT", "CL=F"]
    names = {"SLX": "Steel ETF (SLX)", "CARZ": "Auto ETF (CARZ)", "LIT": "Lithium (LIT)", "CL=F": "Crude Oil (WTI)"}
    
    for i, ticker in enumerate(display_order):
        if ticker in market_data:
            data = market_data[ticker]
            price = data['price']
            change = data['change']
            
            with m_cols[i]:
                st.metric(
                    label=names[ticker],
                    value=f"${price:,.2f}",
                    delta=f"{change:.2f}%"
                )
                # Optional: Mini chart
                st.line_chart(data['hist'], height=100)



# Section 3: Market Reports
st.header("3. Market Reports")

col_reports_refresh, _ = st.columns([1, 6])
with col_reports_refresh:
    if st.button("Refresh Reports"):
        st.rerun()

reports, error = get_strategic_reports()

if error:
    st.error(f"Error Message from Google: {error}") # Show exact error
    st.warning("Ensure your API Key has 'Custom Search API' enabled in Google Cloud Console.")
    
    # Mock data for demonstration if API fails (so the user sees the UI)
    st.markdown("### *Demo View (API Keys missing)*")
    reports = [
        {"title": "The future of mobility 2030", "snippet": "McKinsey's perspective on autonomous driving...", "link": "#"},
        {"title": "Automotive Landscape 2025", "snippet": "BCG report on EV adoption rates in Europe...", "link": "#"},
        {"title": "Software-Defined Vehicles", "snippet": "Deloitte's analysis of the shift to software...", "link": "#"}
    ]

if "show_all_reports" not in st.session_state:
    st.session_state["show_all_reports"] = False

if reports:
    # Determine how many to show
    # Default = 3, Expanded = All (up to 10)
    visible_reports = reports if st.session_state["show_all_reports"] else reports[:3]
    
    # Display in a grid
    cols = st.columns(3)
    for i, report in enumerate(visible_reports):
        with cols[i % 3]:
            st.markdown(f"""
            <div class="report-card">
                <div class="report-title">{report.get('title')}</div>
                <div class="report-snippet">{report.get('snippet')}</div>
                <a class="report-link" href="{report.get('link')}" target="_blank">Read Report</a>
            </div>
            """, unsafe_allow_html=True)
            
    # Load More Button
    if not st.session_state["show_all_reports"] and len(reports) > 3:
        if st.button("Load More Reports"):
            st.session_state["show_all_reports"] = True
            st.rerun()
    elif st.session_state["show_all_reports"]:
        if st.button("Show Less"):
            st.session_state["show_all_reports"] = False
            st.rerun()
else:
    st.info("No live reports found for this query.")
    st.markdown("### *Demo View (No live results)*")
    
    # Fallback to demo data so the UI isn't empty
    demo_reports = [
        {"title": "The future of mobility 2030", "snippet": "McKinsey's perspective on autonomous driving...", "link": "#"},
        {"title": "Automotive Landscape 2025", "snippet": "BCG report on EV adoption rates in Europe...", "link": "#"},
        {"title": "Software-Defined Vehicles", "snippet": "Deloitte's analysis of the shift to software...", "link": "#"}
    ]
    cols = st.columns(3)
    for i, report in enumerate(demo_reports):
        with cols[i % 3]:
             st.markdown(f"""
            <div class="report-card">
                <div class="report-title">{report.get('title')}</div>
                <div class="report-snippet">{report.get('snippet')}</div>
                <a class="report-link" href="{report.get('link')}" target="_blank">Read Report</a>
            </div>
            """, unsafe_allow_html=True)




