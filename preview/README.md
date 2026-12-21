# StegoGuard image preview

The Render blueprint exposes two routes. GET /api/health checks the initialized service. POST /api/predict/image accepts a bounded PNG or JPEG multipart upload and uses the original static model weights for a score. Supply X-Preview-Key from an authorized server-side client and keep it out of browser builds.

This preview includes passive image inference. Audio, document analysis, explanations and other original endpoints are outside this deployment entry point. A score alone does not certify a file as safe. Use harmless fixtures, and check memory usage before exposing this preview to broader traffic.
