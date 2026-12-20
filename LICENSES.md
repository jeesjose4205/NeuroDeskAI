# Third-party software

Run `scripts/build.ps1` from the project checkout after setup. The build collects
distribution metadata and available notice files from the Python environment in
`build/notices`. The installed app includes this directory in `_internal/notices`.
The inventory includes development tools that may be absent from the executable.

Before distributing a build, review the exact bundled versions, all entries marked
`CHECK METADATA`, native libraries and any missing license texts. Check Python,
Qt and PySide6, FFmpeg via PyAV, PortAudio, PDFium, CTranslate2 and ONNX Runtime
separately. Review any source distribution and library replacement requirements
for the chosen Qt and FFmpeg builds. The collector does not verify compliance.

Ollama, its models, the Whisper base weights and Tesseract OCR are separate
downloads. Consult the selected model cards and upstream notices before
redistribution. Windows SAPI and installed speech voices come from the host.

## Local preview

The .preview, .runtime312 and .check312 directories are environment-specific and excluded from redistribution. The QR fallback calls the existing Node.js installation's qrcode-terminal package. The offline speech worker uses a local runtime and locally available packages. Neither the parent applications nor their interpreters are part of the intended release. Do not ship these folders. The production build uses Qt PDF output and PDFium page operations. Verify the actual packaged binaries and license files when a release environment becomes available.
