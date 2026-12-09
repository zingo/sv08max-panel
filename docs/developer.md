# Developer guide

## Get the correct screen firmware first

The vendor installer package and the files on the printer do **not** necessarily
contain the TFT currently flashed on the display. For SV08 Max, the newer screen
firmware is published separately:

```text
https://drive.google.com/file/d/1XOXgKyUoE4KwEWtn1HKSe3RECwYUErIx/view?usp=sharing
```

Download it in a browser (Google Drive may require browser confirmation; tools
such as `gdown` can fail). The expected file is:

```text
SV08 MAX screen firmware klipper-1.0.8.tft
size:   10,322,620 bytes
sha256: 7574eaacd461afe878dd750e58c7388af6c5a6a776ba9cd6121d08ff7f5c37a6
```

Keep it in `/tmp` or another local folder; do **not** commit it. Then render:

```bash
python3 tools/tft-page-html.py \
  "/path/to/SV08 MAX screen firmware klipper-1.0.8.tft" \
  10 -o /tmp/page10.html
```

The 2.2.0 `.deb` update package contains an older `众创klipper.tft` that does not
match this newer 5-button/chamber layout; use the separate screen-firmware file
above.

## Map a stock TFT page locally

This is an optional developer workflow. The vendor TFT/HMI and anything extracted
from it stay local and are **not** part of this repository or its releases.

Requirements:

- Python 3.11+ for the external `nxwright` tool.
- A local copy of the printer's vendor `.tft`.
- `nxwright` installed from its own project (Apache-2.0 + OFL fonts):

```bash
python3 -m venv ~/.venvs/nxwright
source ~/.venvs/nxwright/bin/activate
pip install "nxwright @ git+https://github.com/nixiewright/nxwright.git"
```

Render one page as a self-contained HTML map, including the page background:

```bash
python3 tools/tft-page-html.py /path/to/printer.tft 10 -o page10.html
```

Render every page, with a Prev/Index/Next bar and an index page:

```bash
python3 tools/tft-page-html.py "/path/to/SV08 MAX screen firmware klipper-1.0.8.tft" \
  --all -o ~/Projects/3dprint/SV08_Max/tft-pages
```

That writes `source/`, `html/`, and `listings/` under the output folder. Keep
the output outside the repository; it contains vendor-derived assets.

The script decompiles into a temporary folder, reads the page TOML, builds an
object map, and calls `tools/render-page.py --background ...`. Add
`--source-dir /tmp/tft-src` to keep the decompiled source for inspection.

Useful commands from nxwright:

```bash
nxwright tft-listing /path/to/printer.tft      # page/object names and code
nxwright decompile /path/to/printer.tft /tmp/tft-src
```

`tft-listing` is best for object names and event code; page geometry/backgrounds
come from the decompiled source. Unknown names may be synthesized by nxwright
(e.g. `text10`), while serial probing may show the vendor's original names.

Serial-only alternative when nxwright is unavailable:

```bash
sudo tools/probe-page.sh 10
python3 tools/render-page.py page10.json -o page10.html

# focus on specific text objects from nxwright/decompiled source
sudo tools/probe-page.sh 10 --text-ids text10,text11,text12,text13
```

Always double-check names against the **currently flashed** TFT: a local vendor
TFT can differ from the printer's firmware.

## Licensing and vendor files

- `nxwright` is external and is **not** bundled or redistributed here.
- Do not commit the vendor `.tft`/`.HMI`, extracted pictures, decompiled source,
  or generated HTML that embeds vendor assets.
- Object names/geometry are used locally for compatibility mapping only.
