# Lapin Tunnelma

Lapin tunnelmaa televisioon: revontulet, nuotio, lumisade ja kynttilät koko ruudulla. Ilmainen Google TV- ja
Android TV -sovellus ilman mainoksia, kirjautumista tai verkkoyhteyttä.

![Revontulet](store/screenshot-1-revontulet.png)

## Kaukosäädin

| Painike | Toiminto |
|---|---|
| Vasen, oikea | Vaihda maisemaa |
| Ylös, alas | Nuotio tai lähikuva (tuli) |
| OK | Asetukset: äänenvoimakkuus, himmennys, uniajastin, kello |
| Toisto/tauko | Mykistä |
| Takaisin | Sulje asetukset tai sovellus |

## Building (English)

Not yet compiled or tested on a TV. Needs JDK 17+ and Android SDK 36:

    sh ./gradlew assembleDebug
    adb install -r app/build/outputs/apk/debug/app-debug.apk

The debug build can also be tested on an Android phone. Swipe left or right for the scene, up or down for
the variant, and tap for the menu. In the menu, tap the left or right half of a row to change it, and tap
outside to close. This is off in release builds: `PHONE_SUPPORT` in `app/build.gradle` and the launcher
icon in `app/src/debug/AndroidManifest.xml`.

GitHub also builds a test APK on every push: Actions > Build APK > Artifacts.

Developing with Claude Code: open the folder and start `claude`. Instructions are in `CLAUDE.md`, and
planned scenes are in `docs/SCENES.md`.

## Lisenssi

MIT, katso [LICENSE](LICENSE).
