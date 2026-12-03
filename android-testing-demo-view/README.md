# Android Testing Demo — View (Espresso)

Login + Todo two-screen app demonstrating Espresso UI automation on XML View layout.

## Tech Stack

| Component | Technology |
|-----------|-----------|
| UI | XML Layout + Material Components |
| Architecture | MVVM + LiveData |
| Testing | Espresso 3.6.1 |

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
HTML and XML reports are uploaded as the `android-ui-reports-android-testing-demo-view`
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
