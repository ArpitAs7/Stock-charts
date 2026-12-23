import csv, datetime as dt, io, json, os, shutil, urllib.request, zipfile

URL = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{}_F_0000.csv.zip"
SERIES = {"EQ", "BE", "BZ", "SM", "ST"}
os.makedirs("raw", exist_ok=True)
os.makedirs("site/data", exist_ok=True)

day = dt.date(2024, 1, 1)
while day <= dt.date.today():
    path = f"raw/{day:%Y%m%d}.zip"
    if not os.path.exists(path):
        try:
            req = urllib.request.Request(URL.format(f"{day:%Y%m%d}"), headers={"User-Agent": "Mozilla/5.0"})
            body = urllib.request.urlopen(req, timeout=30).read()
            zipfile.ZipFile(io.BytesIO(body))  # reject error pages
            with open(path, "wb") as f:
                f.write(body)
        except Exception as e:
            if getattr(e, "code", None) != 404:  # 404 = holiday
                print(day, e)
    day += dt.timedelta(days=1)

stocks = {}
files = sorted(n for n in os.listdir("raw") if n.endswith(".zip"))
for name in files:
    with zipfile.ZipFile("raw/" + name) as z:
        text = z.read(z.namelist()[0]).decode("utf-8-sig")
    for r in csv.DictReader(io.StringIO(text)):
        if r["SctySrs"] in SERIES:
            stocks.setdefault(r["TckrSymb"], {})[r["TradDt"]] = [
                float(r["OpnPric"]), float(r["HghPric"]), float(r["LwPric"]),
                float(r["ClsPric"]), int(r["TtlTradgVol"])]

if not stocks:
    raise SystemExit("No data downloaded")

# NSE indices: one CSV per day
IDX = "https://nsearchives.nseindia.com/content/indices/ind_close_all_{}.csv"
os.makedirs("raw/idx", exist_ok=True)

def number(text, default=0.0):
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return default

for name in files:
    day = dt.datetime.strptime(name[:8], "%Y%m%d")
    path = f"raw/idx/{name[:8]}.csv"
    if not os.path.exists(path):
        try:
            req = urllib.request.Request(IDX.format(f"{day:%d%m%Y}"), headers={"User-Agent": "Mozilla/5.0"})
            body = urllib.request.urlopen(req, timeout=30).read()
            if not body.lstrip(b"\xef\xbb\xbf").startswith(b"Index Name"):
                raise ValueError("not an index file")
            with open(path, "wb") as f:
                f.write(body)
        except Exception as e:
            print("index", day.date(), e)
            continue
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            close = number(r["Closing Index Value"])
            if close:
                symbol = r["Index Name"].strip().upper().replace("/", "-")
                stocks.setdefault(symbol, {})[f"{day:%Y-%m-%d}"] = [
                    number(r["Open Index Value"], close), number(r["High Index Value"], close),
                    number(r["Low Index Value"], close), close, int(number(r.get("Volume", "")))]

# Sensex is a BSE index: add sensex.csv (Date, Open, High, Low, Close) to the repository
if os.path.exists("sensex.csv"):
    with open("sensex.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            r = {k.strip().lower(): v.strip() for k, v in row.items() if k and v}
            for fmt in ("%d-%B-%Y", "%d-%b-%Y", "%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d %B %Y"):
                try:
                    day = dt.datetime.strptime(r.get("date", ""), fmt)
                except ValueError:
                    continue
                close = number(r.get("close", ""))
                if close:
                    stocks.setdefault("SENSEX", {})[f"{day:%Y-%m-%d}"] = [
                        number(r.get("open", ""), close), number(r.get("high", ""), close),
                        number(r.get("low", ""), close), close, 0]
                break
for symbol, prices in stocks.items():
    with open(f"site/data/{symbol}.json", "w") as f:
        json.dump(prices, f, separators=(",", ":"))
with open("site/symbols.json", "w") as f:
    json.dump(sorted(stocks), f)
shutil.copy("index.html", "site/index.html")
print(len(files), "days,", len(stocks), "stocks")
