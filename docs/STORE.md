# Google Play

Package name `fi.lapintunnelma.tv`, default language Finnish (`fi-FI`), app, free.
Limits: name 30 characters, short description 80, full description 4,000.

## Suomi (fi-FI)

**Nimi:** Lapin Tunnelma

**Lyhyt kuvaus:** Revontulet, nuotio ja lumisade television täydeltä

**Pitkä kuvaus:**

Tuo Lapin rauha olohuoneeseen. Lapin Tunnelma muuttaa television ikkunaksi revontulten alle tai
nuotion ääreen.

• Revontulet jäätyneen järven yllä
• Nuotio lumisessa metsässä
• Lumisade kuusimetsässä, jossa metsäjänis käy silloin tällöin
• Oma musiikki taustalle: käynnistä se ensin musiikkisovelluksessa, joka tukee taustatoistoa
• Uniajastin 12 tuntiin asti, himmennys ja kello
• Toimii ilman verkkoyhteyttä
• Ei mainoksia, ei kirjautumista, ei tietojen keräämistä

Maisemat ovat äänettömiä, ja ne on luotu tietokoneella.

Jäniksen 3D-malli: ”RABBIT - Realistic 3D Model (DEMO FREE)”, WildMesh 3D, CC BY-NC 4.0, muokattu.
Kaikki tekijät: https://github.com/olljanat-ai/lapin-tunnelma/blob/main/docs/CREDITS.md

## English (en-US)

**Name:** Lapin Tunnelma

**Short description:** Northern lights, a campfire and snowfall to fill your TV screen

**Full description:**

Bring the calm of Lapland into your living room. Lapin Tunnelma ("the mood of Lapland") turns your TV into
a window under the northern lights or a seat by the campfire.

• Northern lights above a frozen lake
• A campfire in a snowy forest
• Snowfall in a spruce forest, where a mountain hare visits now and then
• Your own music in the background: start it first in a music app that supports background play
• Sleep timer up to 12 hours, dimming and a clock
• Works without a network connection
• No ads, no sign-in, no data collection

The scenes are silent and computer-generated.

Hare 3D model: "RABBIT - Realistic 3D Model (DEMO FREE)" by WildMesh 3D, CC BY-NC 4.0, changed.
All credits: https://github.com/olljanat-ai/lapin-tunnelma/blob/main/docs/CREDITS.md

## Images

All are in `store/`: `icon-512.png`, `feature-graphic-1024x500.png`, `tv-banner-1280x720.png` and three TV screenshots.
The screenshots are frames of the app's own videos.

## App content form

| Question | Answer |
|---|---|
| Privacy policy | https://github.com/olljanat-ai/lapin-tunnelma/blob/main/docs/PRIVACY.md |
| Ads | No |
| Sign-in needed | No |
| Data safety | No data collected or shared |
| Advertising ID | Not used |
| Target age | 13 and over. Choosing younger ages brings in the Families policy |
| News, health, financial, government app | No |

## Before release

- Raise `versionCode` for every upload.
- Play takes an app bundle (`gradlew bundleRelease`), signed with an upload key. Create the key yourself, keep it out
  of the repository and back it up.
- Add the Android TV form factor in Play Console.
- Check that the name Lapin Tunnelma is free to use in Google Play and as a trademark.
- The hare may not be used commercially. Before adding ads, a price or in-app purchases, remove `snowfall_hare` or
  replace the hare.
- The icon (`store/icon-512.png` and `ic_launcher*`) is cropped from the aurora video and shows the bought spruces, whose
  license forbids use in a logo. Replace it with a picture without them, or get the author's permission.
