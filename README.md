# Lapin Tunnelma

Lapin tunnelmaa televisioon: revontulet, nuotio ja lumisade koko ruudulla. Ilmainen Google TV- ja
Android TV -sovellus ilman mainoksia, kirjautumista tai verkkoyhteyttä.

## Maisemat

Kuvat ovat sovelluksen videoista.

### Revontulet

![Vihreät revontulet jäätyneen järven ja valaistun mökin yllä](store/screenshot-1-revontulet.png)

### Tuli

![Nuotio lumisessa metsässä yöllä, vieressä pino koivuhalkoja](store/screenshot-2-nuotio.png)

### Lumisade

Metsäjänis, kettu, ilves tai poro vasansa kanssa käy aukiolla silloin tällöin, ja joskus harvoin karhu.

![Lumisade kuusimetsässä hämärässä, aukiolla istuu valkoinen jänis](store/screenshot-3-lumisade.png)

## Kaukosäädin

| Painike | Toiminto |
|---|---|
| Vasen, oikea | Vaihda maisemaa |
| OK | Asetukset: himmennys, uniajastin (15 min – 12 h), kello |
| Toisto/tauko | Ohjaa musiikkisovellusta |
| Takaisin | Sulje asetukset tai sovellus |

Sovellus on suomeksi, kun laitteen kieli on suomi, ja muuten englanniksi.

## Oma musiikki

Maisemat ovat äänettömiä. Käynnistä musiikki ensin musiikkisovelluksessa ja avaa sitten Lapin Tunnelma:
musiikki jatkuu taustalla, jos musiikkisovellus tukee taustatoistoa. Uniajastin pysäyttää myös musiikin.

## Building (English)

GitHub builds a test APK on every push: Actions > Build APK > Artifacts.

To build it yourself you need JDK 17+, Android SDK 36 and the GitHub CLI. The videos are not in git, so
download them first (`docs/MEDIA.md`):

    sh tools/fetch-media.sh
    sh ./gradlew assembleDebug
    adb install -r app/build/outputs/apk/debug/app-debug.apk

The debug build can also be tested on an Android phone. Swipe left or right for the scene, up or down for
the variant, and tap for the menu. In the menu, tap the left or right half of a row to change it, and tap
outside to close. This is off in release builds: `PHONE_SUPPORT` in `app/build.gradle` and the launcher
icon in `app/src/debug/AndroidManifest.xml`.

Developing with Claude Code: open the folder and start `claude`. Instructions are in `CLAUDE.md`, and
planned scenes are in `docs/SCENES.md`.

## Lisenssi

MIT, katso [LICENSE](LICENSE).
