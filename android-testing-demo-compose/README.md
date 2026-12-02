# Android Testing Demo — Compose (Compose UI Test)

Login + Todo two-screen app demonstrating Compose UI Test automation on Jetpack Compose.

## Tech Stack

| Component | Technology |
|-----------|-----------|
| UI | Jetpack Compose + Material3 |
| Architecture | MVVM + StateFlow |
| Navigation | Navigation Compose |
| Testing | Compose UI Test (ui-test-junit4) |

## Run Tests

Requires a connected Android device or running emulator (minSdk 29).

```bash
./gradlew connectedAndroidTest
```

The PR CI runs the same instrumentation tests on an API 29 x86_64 emulator
with animations disabled:

```bash
./gradlew connectedDebugAndroidTest
```

CI also runs `./gradlew test` separately for local unit tests. Instrumentation
HTML and XML reports are uploaded as the `android-ui-reports-android-testing-demo-compose`
artifact, including when the tests fail.

## Test Cases

| ID | Scenario |
|----|---------|
| TC-001 | Login button disabled when fields empty |
| TC-002 | Login button enabled after filling both fields |
| TC-003 | Login navigates to Todo screen |
| TC-004 | Adding task appears in list |
| TC-005 | Checking task marks as complete |
| TC-006 | Deleting task removes from list |
