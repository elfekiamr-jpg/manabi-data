"""Upload climate_change_factors.parquet to the public manabi-data release 'climate-v1'.
Run in Colab:  %run publish_climate.py   (asks for a GitHub token with Contents: Read and write; the
token is typed into a hidden box and never saved)."""
import getpass, os, requests

OWNER, REPO, TAG = "elfekiamr-jpg", "manabi-data", "climate-v1"
FILE = "climate_change_factors.parquet"
assert os.path.exists(FILE), f"{FILE} not found - run the build step first"

token = getpass.getpass("GitHub token: ")
H = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
api = f"https://api.github.com/repos/{OWNER}/{REPO}"
r = requests.get(f"{api}/releases/tags/{TAG}", headers=H)
if r.status_code == 404:
    r = requests.post(f"{api}/releases", headers=H, json={
        "tag_name": TAG, "name": "Climate-change factors (NEX-GDDP-CMIP6, SSP2-4.5 / SSP5-8.5)"})
r.raise_for_status()
rel = r.json()
for a in requests.get(f"{api}/releases/{rel['id']}/assets", headers=H, params={"per_page": 100}).json():
    if a["name"] == FILE:
        requests.delete(f"{api}/releases/assets/{a['id']}", headers=H)
with open(FILE, "rb") as fh:
    up = requests.post(f"https://uploads.github.com/repos/{OWNER}/{REPO}/releases/{rel['id']}/assets",
                       params={"name": FILE}, data=fh,
                       headers={**H, "Content-Type": "application/octet-stream"})
print("OK" if up.status_code < 300 else f"FAILED {up.status_code} {up.text[:200]}")
print(f"https://github.com/{OWNER}/{REPO}/releases/tag/{TAG}")
