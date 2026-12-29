# Nightfall

[Open the interactive demo](https://kashifsmerchant.github.io/kashifsmerchant/projects/nightfall/)

**An offline sleep journal for Oura exports.** Explore one night in detail, then compare it with up to 30 recorded nights. A single HTML file contains the charts, importer and a month of synthetic readings.

[Download the viewer](index.html) using GitHub’s **Download raw file** button, then open it in a modern desktop browser. The demo starts immediately. No setup, sign-in or API key is needed.

![Nightfall showing synthetic sleep stages, overnight biometrics and a two-week comparison](preview.png)

## Try it

1. Pick a bar to inspect that night’s sleep stages, bedtime, wake time and overnight readings.
2. Change **Time asleep** to HRV, average heart rate, breathing rate, efficiency or a stage duration. Switch between 7, 14 and 30 recorded nights.
3. Choose **Import Oura file** and try the [seven-night synthetic CSV](sample.csv). **Clear** restores the full demo.

## Explore an export

Request a download through **Export data** in the Oura Membership Hub. When it’s ready, open the viewer and select the ZIP or the extracted sleep file. See [Oura’s export guide](https://support.ouraring.com/hc/en-us/articles/360025441594-Export-Share-Your-Oura-Data) for the current steps.

| Input | What the viewer reads |
| --- | --- |
| Membership Hub ZIP | Only the member named `sleepmodel.csv`, typically under `App Data`. For encrypted or ZIP64 archives, extract the CSV first. |
| Sleep CSV | UTF-8 with semicolon, comma or tab separators. The required fields are `day` and `total_sleep_duration`. Legacy `Date` and `Total Sleep Duration` headers also work. |
| [V2 sleep JSON](https://cloud.ouraring.com/v2/docs) | A single sleep period, a list of periods, or an object with a `data` array. Each import reads one file. |

Durations use seconds. Dates use YYYY-MM-DD. A daily score file alone lacks the period durations needed here. The sleep file can be up to 64 MiB and 100,000 records. ZIP decompression uses the browser’s native DEFLATE support. If unavailable, choose the extracted CSV.

## Reading the charts

- **Night selection** keeps the longest `long_sleep` period per recorded date. Rows without a type also qualify. The viewer counts skipped periods, duplicates and invalid records. Averages use only available readings. Gaps in calendar dates do not add zeroes.
- **Timing** follows the clock times in the file, independent of the viewing device’s time zone. The ring shows time asleep divided by time in bed. Efficiency uses the export value, falling back to this ratio when both durations are available.
- **Stages** use the reported totals and a separate five-minute sequence when present. A dash marks a missing value. The viewer never invents a timeline from summary totals.
- **Trends** compare the selected reading with the mean of the displayed nights, including the selected night. Efficiency differences use percentage points. HRV is measured in milliseconds, heart rate in beats per minute and breathing rate in breaths per minute.

## Local processing

The browser reads the selected file in memory. The viewer makes no network requests and uses no cookies or browser storage. A successful import replaces the current view. Reloading or clearing returns to the demo. The original export remains wherever you saved it. This is a file viewer with manual refresh.

## Verification

Run `node --test nightfall.test.cjs` with Node.js 22 or later. Tests cover the synthetic fixture, date and period selection, missing values, CSV and JSON variants, ZIP integrity and the inline script hashes. The viewer itself requires only a browser.

Nightfall is an independent project unaffiliated with Oura.
