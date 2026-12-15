"""Patch Streamlit's static index.html at Docker build time with full SEO, favicon, and AdSense tags."""

import pathlib
import streamlit


SEO_HEAD = """
<meta name="description" content="Market Analysis by RG — Free Educational Technical Charting &amp; Market Data Analytics Terminal for NIFTY 50, BANK NIFTY, Indian F&amp;O Option Chain, Mutual Funds NAV, NSE/BSE Stocks, Crypto, Forex &amp; Commodities." />
<meta name="keywords" content="Market Analysis by RG, MarketLiveTrend, NIFTY 50 live chart, BANK NIFTY analysis, Indian Option Chain, Mutual Funds NAV India, Technical Analysis Terminal" />
<meta name="author" content="Rajput Gauravsingh" />
<meta name="robots" content="index, follow, max-image-preview:large" />
<link rel="canonical" href="https://marketlivetrend.site/" />
<link rel="icon" type="image/png" href="https://marketanalysispro.github.io/market-analysis-app/logo.png" />
<link rel="apple-touch-icon" href="https://marketanalysispro.github.io/market-analysis-app/logo.png" />
<meta property="og:type" content="website" />
<meta property="og:site_name" content="Market Analysis by RG" />
<meta property="og:url" content="https://marketlivetrend.site/" />
<meta property="og:title" content="Market Analysis by RG — Live Market Terminal" />
<meta property="og:description" content="Educational Technical Charting &amp; Market Data Analytics Software for NIFTY 50, BANK NIFTY, Indian F&amp;O Option Chain, Mutual Funds NAV, Crypto, Forex &amp; Commodities." />
<meta property="og:image" content="https://marketanalysispro.github.io/market-analysis-app/logo.png" />
<meta name="google-adsense-account" content="ca-pub-1904737570039747" />
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-1904737570039747" crossorigin="anonymous"></script>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "WebSite",
  "name": "Market Analysis by RG",
  "alternateName": ["MarketLiveTrend", "Market Analysis Powered by RG"],
  "url": "https://marketlivetrend.site/"
}
</script>
""".strip()


def main():
    index_path = pathlib.Path(streamlit.__file__).parent / "static" / "index.html"
    html = index_path.read_text(encoding="utf-8")

    html = html.replace(
        "<title>Streamlit</title>",
        "<title>Market Analysis by RG — Live NIFTY 50, BANK NIFTY, Option Chain, Mutual Funds &amp; Global Charts</title>",
    )
    html = html.replace(
        "<noscript>You need to enable JavaScript to run this app.</noscript>",
        "<noscript><h1>Market Analysis by RG</h1><p>Educational Technical Charting &amp; Market Data Analytics Software for NIFTY 50, BANK NIFTY, Indian F&amp;O Option Chain, Mutual Funds NAV, NSE/BSE Stocks, Crypto, Forex &amp; Commodities. Operated by Rajput Gauravsingh.</p></noscript>",
    )
    if "ca-pub-1904737570039747" not in html:
        html = html.replace("</head>", SEO_HEAD + "\n</head>", 1)

    index_path.write_text(html, encoding="utf-8")
    print(f"Patched {index_path} successfully.")


if __name__ == "__main__":
    main()
