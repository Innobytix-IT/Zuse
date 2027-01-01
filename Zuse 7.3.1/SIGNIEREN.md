# Zuse.exe signieren

## Warum?

Windows 11 blockiert mit **Smart App Control** (und in Schulen oft mit **WDAC/App Control for Business**) jede unsignierte EXE ohne bekannte Reputation. Das ist keine Warnung, die man wegklicken kann. Die Datei startet einfach nicht („Eine Anwendungssteuerungsrichtlinie hat diese Datei blockiert“).

Beim Test am 01.01.2027 ist genau das passiert. Die Ereignisanzeige (Microsoft-Windows-CodeIntegrity, Ereignis 3077) meldet dazu, dass Zuse.exe „did not meet the Enterprise signing level“.

Abhilfe schafft nur eine **Authenticode-Signatur mit einem öffentlich vertrauenswürdigen Zertifikat**. Ein selbst erstelltes Zertifikat genügt nicht.

> ⚠️ **Smart App Control nicht zum Testen abschalten.** Einmal ausgeschaltet, lässt es sich nur durch eine Neuinstallation von Windows wieder einschalten.

## Was im Projekt schon vorbereitet ist

| Datei | Inhalt |
|---|---|
| `.github/workflows/build.yml` | Schritte „Azure-Anmeldung“, „EXE signieren“ und „Signatur prüfen“. Sie laufen nur, wenn die Repository-Variable `ZUSE_SIGNIEREN` den Wert `ja` hat. |
| `zuse_version_info.txt` | Herausgeber, Produktname und Version in der EXE. `CompanyName` sollte zum Namen im Zertifikat passen. |
| `zuse.spec` | bindet die Versionsinfo ein; UPX ist abgeschaltet, weil UPX-gepackte Dateien häufig Fehlalarme auslösen. |

## Einrichtung mit Azure Artifact Signing

Artifact Signing ist Microsofts Signierdienst; bis 2025 hieß er „Trusted Signing“. Das Zertifikat verwaltet der Dienst, es liegt nie als Datei herum. Die GitHub-Action ist [`azure/artifact-signing-action`](https://github.com/Azure/artifact-signing-action).

Diese Schritte musst du selbst erledigen, denn sie betreffen deine Identität und dein Azure-Konto:

1. **Azure-Abonnement** anlegen oder ein vorhandenes nutzen. Der Dienst kostet eine monatliche Gebühr; den aktuellen Preis nennt die Produktseite.
2. Im Azure-Portal ein **Artifact-Signing-Konto** anlegen. Die Region bestimmt den Endpunkt, z. B. `https://weu.codesigning.azure.net/` für Westeuropa.
3. **Identitätsprüfung** für *Public Trust* beantragen, als Organisation (InnoBytix-IT) oder als Einzelperson. Der geprüfte Name steht später als Herausgeber in der Signatur.
4. Ein **Zertifikatprofil** vom Typ *Public Trust* anlegen.
5. Eine **App-Registrierung** (Microsoft Entra ID) mit *Federated Credential* für dieses GitHub-Repository anlegen. Dann meldet sich GitHub ohne Passwort per OIDC an.
6. Der App-Registrierung die Rolle **„Artifact Signing Certificate Profile Signer“** auf dem Signierkonto geben.
7. Im GitHub-Repository unter *Settings → Secrets and variables → Actions* eintragen:

   | Art | Name | Wert |
   |---|---|---|
   | Secret | `AZURE_CLIENT_ID` | Anwendungs-ID der App-Registrierung |
   | Secret | `AZURE_TENANT_ID` | Mandanten-ID |
   | Secret | `AZURE_SUBSCRIPTION_ID` | Abonnement-ID |
   | Variable | `AZURE_SIGNING_ENDPOINT` | Endpunkt aus Schritt 2 |
   | Variable | `AZURE_SIGNING_ACCOUNT` | Name des Signierkontos |
   | Variable | `AZURE_CERTIFICATE_PROFILE` | Name des Zertifikatprofils |
   | Variable | `ZUSE_SIGNIEREN` | `ja` |

8. Den Build starten (Tag `v…` pushen oder „Run workflow“). Der Schritt „Signatur prüfen“ bricht ab, wenn die EXE danach nicht gültig signiert ist.

## Alternative: klassisches Code-Signing-Zertifikat

Ein OV- oder EV-Zertifikat einer Zertifizierungsstelle funktioniert ebenso. Seit 2023 liegen solche Schlüssel immer auf Hardware (USB-Token oder Cloud-HSM). Signiert wird dann lokal mit `signtool sign /fd SHA256 /tr http://timestamp.acs.microsoft.com /td SHA256 Zuse.exe` bzw. mit dem Zeitstempeldienst des Anbieters. Die CI-Schritte oben müssten dafür angepasst werden.

## Nach dem Signieren prüfen

- Rechtsklick auf die EXE → *Eigenschaften* → *Digitale Signaturen*: Der Herausgeber muss erscheinen.
- Auf einem Rechner mit eingeschaltetem Smart App Control starten. Smart App Control prüft **alles, was geladen wird**, nicht nur die EXE. Die Ein-Datei-EXE von PyInstaller entpackt beim Start Python-DLLs und `.pyd`-Dateien. Die Dateien aus der offiziellen python.org-Installation sind von der Python Software Foundation signiert. Blockiert Smart App Control trotzdem, nennt die Ereignisanzeige (CodeIntegrity) die betroffene Datei. Dann hilft der *onedir*-Modus von PyInstaller, in dem jede Datei einzeln signiert werden kann.
- Eine neue Signatur hat anfangs noch keine Reputation. SmartScreen kann deshalb in den ersten Wochen noch warnen, Smart App Control erkennt signierte Dateien aber am Herausgeber.
