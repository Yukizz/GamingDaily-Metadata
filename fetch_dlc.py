import json, os, re, time, urllib.parse, urllib.request

CLIENT_ID = os.environ["IGDB_CLIENT_ID"]
SECRET = os.environ["IGDB_CLIENT_SECRET"]

def post(url, data=None, headers={}):
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

token = post("https://id.twitch.tv/oauth2/token?" + urllib.parse.urlencode(
    {"client_id": CLIENT_ID, "client_secret": SECRET,
     "grant_type": "client_credentials"}))["access_token"]

# game_type: 1 = DLC, 2 = expansion, 4 = standalone expansion
query = f"""
fields name, summary, url, game_type, parent_game.name, cover.image_id,
  platforms.name, first_release_date, release_dates.date, release_dates.human;
where game_type = (1,2,4) & first_release_date > {int(time.time())};
sort first_release_date asc;
limit 200;
"""
rows = post("https://api.igdb.com/v4/games", query.encode(),
            {"Client-ID": CLIENT_ID, "Authorization": "Bearer " + token})

games = []
for g in rows:
    date = g["first_release_date"]
    parent = g.get("parent_game", {}).get("name", "")
    name = g["name"]
    if parent and parent.lower() not in name.lower():
        name = f"{parent}: {name}"
    human = next((d.get("human", "") for d in g.get("release_dates", [])
                  if d.get("date") == date), "")
    human = human or time.strftime("%b %d, %Y", time.gmtime(date))
    exact = re.match(r"[A-Z][a-z]{2} \d{1,2}, \d{4}$", human)
    games.append({
        "id": f"dlc-{g['id']}",
        "igdbId": str(g["id"]),
        "name": name,
        "summary": g.get("summary", "")[:500],
        "cover": {"imageId": g.get("cover", {}).get("image_id", "")},
        "platforms": [{"name": p["name"]} for p in g.get("platforms", [])],
        "primaryRelease": {"timestamp": date * 1000, "human": human,
                           "precision": "exact" if exact else "estimated"},
        "status": "announced",
        "releaseType": "DLC" if g["game_type"] == 1 else "EXPANSION",
        "parentGameName": parent,
        "igdbUrl": g.get("url", ""),
    })

# Never replace a good list with an empty one.
if not games:
    raise SystemExit("IGDB returned nothing; keeping the old dlc.json")

with open("dlc.json", "w", encoding="utf-8") as f:
    json.dump({"games": games}, f, ensure_ascii=False, indent=1)
print(f"Saved {len(games)} entries")
