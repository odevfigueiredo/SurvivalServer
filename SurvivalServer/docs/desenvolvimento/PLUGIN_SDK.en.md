# Survival Hub SDK

The v1 runtime loads declarative text pages. The Core works without plugins. Installing a page adds no processes or external runtime dependencies.

Start in the `SurvivalServer/` directory inside the repository. Copy the [example](../../sdk/example/) into your project. Edit `manifest.in.json` with a stable ID, a `major.minor.patch` version, your name and the license you chose. Edit `page.json` to provide a title and up to 16 sections with `heading` and `text`. The renderer displays plain text. You can include `README.md` and `LICENSE.txt`.

~~~sh
python sdk/plugin.py pack sdk/example checklist.survivalplugin
python sdk/plugin.py verify checklist.survivalplugin
~~~

Open **Plugins** as an administrator. Review the author, license, package checksum, signature status, compatibility and page publishing permission. Approve to install those exact bytes. Reader accounts can open an enabled page within its assigned audience. This works when your browser can reach the server on the LAN, even without internet access.

To publish from a public GitHub repository, add `--files output-folder` to the package command and commit the generated files. The directory can be the repository root or a subdirectory referenced by a full commit URL. Preserve file bytes across line-ending conversions. Repository root URLs resolve to the latest published release, falling back to HEAD if there is no release. The installer pins the commit before reading the files.

The [manifest schema](../../sdk/survival-plugin.v1.schema.json) describes the allowed fields. The SDK and installer share strict validation. Packages are ZIP files up to 512 KiB with allowed root entries only. The server verifies paths, declared sizes, CRC, SHA-256 and any Ed25519 signature. It does not extract files or execute third-party code.

To sign a package, use `--signer key-id --private-key /path/to/private.pem`. Keep the private key off the server. The operator provisions the matching public key as `key-id.pem` in the trusted directory specified by `SURVIVAL_HUB_TRUST_DIR`. Signed packages require OpenSSL 3 to verify. Unsigned packages are labeled unverified. A valid signature establishes integrity relative to a trusted key. Assess content separately.

The SQLite registry retains the current package and one previous revision. An update requires a new version, a new review and approval. Rollback restores a validated previous package. Export the current package before removing it if you need to save a copy. The Core backup includes the plugin records. Trusted public keys must be provisioned separately.

See the [Portuguese guide](PLUGIN_SDK.md) for API actions, trust setup, limits and research references.
