# Phases 5 and 6: Outline

Detail each step in this file before starting it: what to build, the tests, and when it is done.

| Step | Result |
|---|---|
| 5.1 Trends and measures | OV-3, OV-4, OV-6, OV-7, OV-13 and AS-2, with definitions tested against hand-calculated examples |
| 5.2 Schedules | Daily, weekly and monthly scans within the scan window. A missed run starts once, not many times |
| 5.3 Known exploitation and EPSS | Data in the signed rule pack, its date shown, and PRI-1 complete |
| 5.4 Reports and scan comparison | Executive, technical and asset reports, OWASP and CWE views, SC-2. Same numbers as the pages, same permissions |
| 5.5 Version-based CVE matching | Always "potential", and never counted in the risk score until confirmed |
| 6.1 Encrypted login details | Key outside the database; values can be replaced but never shown |
| 6.2 Signed-in web scans | Detect a lost session; never report a signed-out scan as complete |
| 6.3 Browser-based crawling | Isolated Chromium with strict limits |
| 6.4 API scanning | OpenAPI import; methods that change data need permission |
| 6.5 Callback server | Runs inside the installation; explains when targets cannot reach it |
