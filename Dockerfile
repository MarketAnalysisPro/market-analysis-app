FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Inject Google AdSense verification meta + script into Streamlit's static index.html so crawlers see it immediately
RUN python -c "import pathlib, streamlit; p = pathlib.Path(streamlit.__file__).parent / 'static' / 'index.html'; s = p.read_text(encoding='utf-8'); tag = '<meta name=\"google-adsense-account\" content=\"ca-pub-1904737570039747\" /><script async src=\"https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-1904737570039747\" crossorigin=\"anonymous\"></script>'; p.write_text(s.replace('</head>', tag + '</head>', 1), encoding='utf-8') if 'ca-pub-1904737570039747' not in s else None"

COPY . .

EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:${PORT:-8501}/_stcore/health || exit 1

CMD ["sh", "-c", "streamlit run app.py --server.port=${PORT:-8501} --server.address=0.0.0.0 --server.headless=true"]
