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
files = sorted(os.listdir("raw"))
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
for symbol, prices in stocks.items():
    with open(f"site/data/{symbol}.json", "w") as f:
        json.dump(prices, f, separators=(",", ":"))
with open("site/symbols.json", "w") as f:
    json.dump(sorted(stocks), f)
shutil.copy("index.html", "site/index.html")
print(len(files), "days,", len(stocks), "stocks")
