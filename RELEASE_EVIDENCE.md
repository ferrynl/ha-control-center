# Release evidence

Native CI 49090213217 passed all ten jobs. Both native Trivy build logs resolved the same manifest digest: sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36 (Trivy 0.77.0). Pin that tested manifest in the Dockerfile and scan each native image before promotion. Scan failures, including unavailable vulnerability databases, fail the workflow. No vulnerabilities are ignored. These checks cover built images, not the existing HAOS installation. The existing experimental HA-apps listing is not updated until the new images and installation are validated.
