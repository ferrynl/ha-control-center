# Release evidence

## 0.2.0-beta.30

- Tested source revision `6538060ca9512ccdee3201e9e1884f81f797bc54`. Foundation, Security First, CodeQL and Engineering Quality succeeded on that commit.
- Native web, CVE worker and Docker worker images were published and their architecture and source revision verified. [Publication workflow](https://github.com/ferrynl/ha-control-center/actions/runs/49993338705)
- AMD64 web image digest `sha256:9adf7b8163ab065bd99d57231cab8b22613c1506fd3add19d71402b22a344b47`.
- ARM64 web image digest `sha256:1b481beef9745266e8d4b65a0eb0a4297895eee3a1a240fa6899462a85565fe5`.
- The [experimental catalogue](https://github.com/ferrynl/ha-apps/pull/142) and [prerelease](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.30) use the verified images.
- Physical HAOS managed worker acceptance remains in #69.

## 0.2.0-beta.28

- Tested source revision `d9b8543ee3545b948f55eb9e81d7da42489a621a`. Foundation, Security First, CodeQL and Engineering Quality succeeded on that commit.
- Native web, CVE worker and Docker worker images were published and their architecture and source revision verified. [Publication workflow](https://github.com/ferrynl/ha-control-center/actions/runs/49990755267)
- AMD64 web image digest `sha256:4835ebb01dd46a1800bf4e9e3f35bc97eb4ab2cee1c4cd163ec9a0c5dfc20b71`.
- ARM64 web image digest `sha256:32f288f33d040a2aa4f10a759c533202973f12fcaa74141d02706cd4877d5d9c`.
- The [experimental catalogue](https://github.com/ferrynl/ha-apps/pull/139) and [prerelease](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.28) use the verified images.
- Physical HAOS managed worker acceptance remains in #69.

## 0.2.0-beta.27

- Tested source revision `8a05cfddd6c24e80d4ad62b1da11131b5299e9a6`. Foundation, Security First, CodeQL and Engineering Quality succeeded on that commit.
- Native web, CVE worker and Docker worker images were published and their architecture and source revision verified. [Publication workflow](https://github.com/ferrynl/ha-control-center/actions/runs/49893543589)
- AMD64 web image digest `sha256:a435bfcf97c3214166bc956541f1daa6bfacaeb0d8a8a8da08a81328b8b90c84`.
- ARM64 web image digest `sha256:43f769a95da711a460fca6d44efc89506d2434c91d1ff80fdedef9b393d26976`.
- The [experimental catalogue](https://github.com/ferrynl/ha-apps/pull/137) and [prerelease](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.27) use the verified images.
- Physical HAOS scan and timeline acceptance remain in #54 and #61.

## 0.2.0-beta.26

- Tested source revision `0c17e482525149f377e3abe9887e0129046a53d7`. Foundation, Security First, CodeQL and Engineering Quality succeeded on that commit.
- Native web, CVE worker and Docker worker images were published and their architecture and source revision verified. [Publication workflow](https://github.com/ferrynl/ha-control-center/actions/runs/49890912724)
- AMD64 web image digest `sha256:a3bc0dd0d5730576b32e4d5e404c26cf17146477f8767170d85d8d9734eb57dd`.
- ARM64 web image digest `sha256:943b1df07b6dbea2e8e8262ce2c601659bf49e0f553925cb2e2641f650145631`.
- The [experimental catalogue](https://github.com/ferrynl/ha-apps/pull/136) and [prerelease](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.26) use the verified images.
- Physical HAOS acceptance remains in #54, #61 and #62. Code scanning alert disposition is tracked in #63.

## 0.2.0-beta.25

- Tested source revision `4a921bf4c2d8bc2954c37b7a8ecc4cb2cc2effff`. Foundation, Security First, CodeQL and Engineering Quality succeeded on that commit.
- Native web, CVE worker and Docker worker images were published and their architecture and source revision verified. [Publication workflow](https://github.com/ferrynl/ha-control-center/actions/runs/49887174160)
- AMD64 web image digest `sha256:2e1d78bded2a77f87b2b28a0c5a2c6aaf63aac45f8f796af2be6c00bfb5c1ff7`.
- ARM64 web image digest `sha256:cecc92da077e88ed22ee944930a8f6f36aa9ad2c85ee927b256068f3c1c98ef5`.
- The [experimental catalogue](https://github.com/ferrynl/ha-apps/pull/135) and [prerelease](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.25) use the verified images.
- Live scanner and HA Bandwidth ingress acceptance remain in #54 and #8.

## 0.2.0-beta.24

- Tested source revision `3478b056bbba08d4e298d98093828b787038f6a4`. Foundation, Security First, CodeQL and Engineering Quality succeeded on that commit.
- Native web, CVE worker and Docker worker images were published and their architecture and source revision verified. [Publication workflow](https://github.com/ferrynl/ha-control-center/actions/runs/49880553227)
- AMD64 web image digest `sha256:15b2930f6327d6269411afffac03515fbe9be22aa3170b1a2735a8d1cd8bc5b3`.
- ARM64 web image digest `sha256:e17930335222098f6108560d11e712d18ff4452ea972cffaeceb8957cefb50b2`.
- The [experimental catalogue](https://github.com/ferrynl/ha-apps/pull/134) and [prerelease](https://github.com/ferrynl/ha-control-center/releases/tag/v0.2.0-beta.24) use the verified images.
- Live scanner and LAN hardware acceptance remain in #54 and #56.

## 0.2.0-beta.15

- Tested source revision: `4d7e2875d7c676df5d126f0eed12095404fdc4ca`.
- Foundation, Security First, CodeQL and Engineering Quality passed on this revision. Native HAOS image builds, acceptance and vulnerability scans passed before publication. [Publication workflow](https://github.com/ferrynl/ha-control-center/actions/runs/49734121077)
- AMD64 image digest: `sha256:3b65aea99c359ed7cbc2fda1289f3ef76986873f519aff576364565107266164`.
- ARM64 image digest: `sha256:cf321e160a3a0636949286f69abf2b602312c89dee1fe1dbba4d27fac58313e9`.
- Both public images were verified by digest, architecture and version before the [experimental catalogue update](https://github.com/ferrynl/ha-apps/pull/125).
- Beta 14 imports were confirmed on real HAOS. Beta 15 settings, restart, continuity and restore still require [HAOS acceptance](https://github.com/ferrynl/ha-control-center/issues/36).

## Historical scanner evidence

Native CI 49090213217 passed all ten jobs. Both native Trivy build logs resolved the same manifest digest: sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36 (Trivy 0.77.0). Pin that tested manifest in the Dockerfile and scan each native image before promotion. Scan failures, including unavailable vulnerability databases, fail the workflow. No vulnerabilities are ignored. These checks cover built images, not the existing HAOS installation. That evidence predates the beta 15 catalogue update.
