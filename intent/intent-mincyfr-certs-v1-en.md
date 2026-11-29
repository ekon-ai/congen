# Instruction for Claude Code: Installing and Verifying Certificates per landing/crt

## Rationale

The user request asks for an instruction for Claude Code to install and verify certificates based on the page `https://www.gosuslugi.ru/landing/crt`. However, the content of that page could not be retrieved: the portal returned only a loading placeholder. Search results do not contain an official certificate installation instruction directly from the Gosuslugi portal page.

**Key context Claude Code must account for:**

The Gosuslugi portal and related Russian services have transitioned to using certificates issued by the Ministry of Digital Development (Mincifry) of Russia. The official source for these certificates is the Gosuslugi page (gosuslugi.ru/crt), which provides download buttons grouped by operating system . Users must install **two certificates**: the root certificate (Russian Trusted Root CA) and the issuing/intermediate certificate (Russian Trusted Sub CA) . Installing only one is insufficient for the trust chain to work.

Users have reported that in Firefox, manual trust configuration may be required after installation, and that browser cache should be cleared for services to work correctly .

**Important warning:** Installing root certificates into trusted stores of an OS or browser creates a theoretical possibility for man-in-the-middle (MITM) attacks by the owner of the root certificate . Claude Code must explicitly warn the user of this risk before executing any commands that modify trusted stores. Note that according to Russian officials, installation of these certificates does not affect access to foreign sites .

**Limitation:** Since the official page could not be retrieved, Claude Code cannot guarantee that this instruction reflects the current requirements of the portal. The user should verify the current certificate files on the Gosuslugi portal (gosuslugi.ru/crt) or contact portal support.

---

## General Preliminary Steps (apply before OS-specific instructions)

Claude Code must perform the following regardless of the operating system:

1. **Request user confirmation** before installing root certificates, explicitly stating the risks described in the Rationale section.
2. **Confirm the path to the certificate files**. The user should have downloaded both the root certificate and the issuing certificate from `https://www.gosuslugi.ru/landing/crt` (or gosuslugi.ru/crt). If the files are absent, direct the user to that page to download the current certificates.
3. **Verify the files** before installation: ensure both files exist and have non-zero size. Use `file` (Linux/macOS) or `Get-Item` (PowerShell) for basic information.
4. **After installation**, guide the user to perform the verification steps for their OS.
5. **Remind the user to clear browser cache** after installation, as this is necessary for correct operation with resources protected by Mincifry certificates .

---

## Windows

### Installation

Claude Code should offer installation via GUI or PowerShell (with administrator rights).

**Option A (GUI):**
1. Double-click the root certificate file (e.g., `russian_trusted_root_ca.cer`).
2. Click "Install Certificate".
3. Select "Local Machine" (requires administrator rights) or "Current User".
4. Select "Place all certificates in the following store".
5. Choose "Trusted Root Certification Authorities".
6. Complete the wizard and confirm the security warning.
7. **Repeat the entire process for the issuing certificate** (`russian_trusted_sub_ca.cer`), placing it in the "Intermediate Certification Authorities" store.

**Option B (PowerShell, run as Administrator):**
```powershell
# Root certificate
Import-Certificate -FilePath "C:\path\to\russian_trusted_root_ca.cer" -CertStoreLocation Cert:\LocalMachine\Root

# Issuing certificate
Import-Certificate -FilePath "C:\path\to\russian_trusted_sub_ca.cer" -CertStoreLocation Cert:\LocalMachine\CA
```
For current user only (no admin rights):
```powershell
Import-Certificate -FilePath "C:\path\to\russian_trusted_root_ca.cer" -CertStoreLocation Cert:\CurrentUser\Root
Import-Certificate -FilePath "C:\path\to\russian_trusted_sub_ca.cer" -CertStoreLocation Cert:\CurrentUser\CA
```

### Verification

1. **Check presence in the store:**
   ```powershell
   Get-ChildItem Cert:\LocalMachine\Root | Where-Object { $_.Subject -like "*Russian Trusted*" }
   Get-ChildItem Cert:\LocalMachine\CA | Where-Object { $_.Subject -like "*Russian Trusted*" }
   ```

2. **Functional check:** Open a target resource (e.g., a Russian bank site or Gosuslugi) and confirm no certificate warnings appear.

3. **Firefox note:** If using Firefox, the browser may use its own certificate store. Users have reported needing to manually set trust for the certificates via Settings → Privacy & Security → Certificates → View Certificates → Authorities tab .

---

## macOS

### Installation

Claude Code should offer installation via Terminal (using `sudo`) or via Keychain Access GUI.

**Option A (Terminal):**
```bash
# Root certificate (system keychain)
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain /path/to/russian_trusted_root_ca.pem

# Issuing certificate (system keychain)
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain /path/to/russian_trusted_sub_ca.pem
```
For current user only:
```bash
security add-trusted-cert -r trustRoot -k ~/Library/Keychains/login.keychain-db /path/to/russian_trusted_root_ca.pem
security add-trusted-cert -r trustRoot -k ~/Library/Keychains/login.keychain-db /path/to/russian_trusted_sub_ca.pem
```

**Option B (Keychain Access GUI):**
1. Open Keychain Access.
2. Select "System" or "login" keychain.
3. Drag the certificate files into the list.
4. Double-click each certificate, expand "Trust", set "When using this certificate" to "Always Trust" .

### Verification

1. **Check via `security`:**
   ```bash
   security find-certificate -a -c "Russian Trusted" -Z /Library/Keychains/System.keychain
   ```
   Or for user keychain:
   ```bash
   security find-certificate -a -c "Russian Trusted" -Z ~/Library/Keychains/login.keychain-db
   ```

2. **Check via `openssl`:** If the certificate is in the system store, verify connection to a target host:
   ```bash
   openssl s_client -connect gosuslugi.ru:443 -showcerts </dev/null 2>/dev/null | openssl x509 -noout -issuer
   ```
   Confirm the issuer matches the installed certificate.

3. **Functional check:** Open a target site in Safari or another browser and confirm no certificate warnings.

---

## Linux

Instructions depend on the distribution. Claude Code should confirm the user's distribution or offer a universal approach with caveats.

### Debian/Ubuntu (and derivatives)

**Installation:**
```bash
sudo cp /path/to/russian_trusted_root_ca.crt /usr/local/share/ca-certificates/
sudo cp /path/to/russian_trusted_sub_ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates -v
```
This follows the approach documented for installing Mincifry certificates on Debian-based systems .

**Verification:**
```bash
trust list | grep -i "Russian"
```
Expected output should include `Russian Trusted Root CA` and `Russian Trusted Sub CA` .

Alternatively, via openssl:
```bash
openssl s_client -connect gosuslugi.ru:443 -CAfile /etc/ssl/certs/ca-certificates.crt </dev/null 2>/dev/null | grep "Verify return code"
```
Expected: `Verify return code: 0 (ok)`.

### RHEL/CentOS/Fedora (and derivatives)

**Installation:**
```bash
sudo cp /path/to/russian_trusted_root_ca.crt /etc/pki/ca-trust/source/anchors/
sudo cp /path/to/russian_trusted_sub_ca.crt /etc/pki/ca-trust/source/anchors/
sudo update-ca-trust
```
This follows the documented procedure for RHEL-family systems .

**Verification:**
```bash
trust list | grep -i "Russian"
```

### Arch Linux

**Installation:**
```bash
sudo cp /path/to/russian_trusted_root_ca.crt /etc/ca-certificates/trust-source/anchors/
sudo cp /path/to/russian_trusted_sub_ca.crt /etc/ca-certificates/trust-source/anchors/
sudo trust extract-compat
```

**Verification:**
```bash
trust list | grep -i "Russian"
```

### General Note for Linux

After installing into the system store, a browser restart may be required. Firefox on some distributions uses its own certificate store and may not automatically pick up system certificates—manual configuration via `about:config` or direct import into Firefox's store may be necessary.

---

## Closing Instructions for Claude Code

1. **Do not execute installation commands without explicit user confirmation.** Offer commands as text so the user can review and run them independently.
2. **If the user reports that the official page `landing/crt` is unavailable or does not contain the files,** advise contacting Gosuslugi support or using alternative official sources (e.g., the Ministry of Digital Development website). Do not download certificates from third-party resources.
3. **Remind the user to download and install both certificates** (root and issuing) and to clear browser cache afterward .
4. **After completing the instruction,** ask the user to report the verification result so adjustments can be made if needed.