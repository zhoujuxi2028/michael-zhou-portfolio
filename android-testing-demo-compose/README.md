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

## Module Map (for Agents)

| Path | Responsibility |
|------|----------------|
| `app/src/main/kotlin/com/michaelzhou/composedemo/MainActivity.kt` | 入口，承载 Compose 内容 |
| `.../navigation/AppNavigation.kt` | Login <-> Todo 路由 |
| `.../login/LoginScreen.kt`、`.../login/LoginViewModel.kt` | 登录 UI 与状态校验 |
| `.../todo/TodoScreen.kt`、`TodoItem.kt`、`TodoViewModel.kt`、`TodoViewModelFactory.kt` | 待办列表 UI / 数据项 / 状态管理（StateFlow）与 Room 注入 |
| `.../db/AppDatabase.kt`、`UserDao.kt`、`TodoDao.kt`、`*Entity.kt` | Room 数据库、DAO 与实体 |
| `.../utils/HashUtils.kt` | 密码哈希辅助 |
| `app/src/test/kotlin/com/michaelzhou/composedemo/**` | 本地单元测试（HashUtils、LoginViewModel、TodoViewModel） |
| `app/src/androidTest/kotlin/com/michaelzhou/composedemo/**` | Compose UI Test（LoginScreenTest、TodoScreenTest） |

- Data flow: `Screen -> ViewModel (StateFlow) -> Dao -> Room`.
- Commands: `./gradlew test` (unit), `./gradlew connectedAndroidTest` (device/emulator, minSdk 29), `./gradlew assembleDebug`.
- Boundary: two-screen demo app; login is local validation only (no backend).
