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

## Module Map (for Agents)

| Path | Responsibility |
|------|----------------|
| `app/src/main/kotlin/com/michaelzhou/viewdemo/login/LoginActivity.kt`、`LoginViewModel.kt` | 登录页（XML View）与状态校验（LiveData） |
| `.../todo/TodoActivity.kt`、`TodoViewModel.kt`、`TodoAdapter.kt`、`TodoItem.kt`、`TodoViewModelFactory.kt` | 待办页、列表适配器与状态管理 |
| `.../db/AppDatabase.kt`、`UserDao.kt`、`TodoDao.kt`、`*Entity.kt` | Room 数据库、DAO 与实体 |
| `.../utils/HashUtils.kt` | 密码哈希辅助 |
| `app/src/main/res/layout/{activity_login,activity_todo,item_todo}.xml` | 页面与列表项布局 |
| `app/src/test/kotlin/com/michaelzhou/viewdemo/**` | 本地单元测试（HashUtils、LoginViewModel、TodoViewModel） |
| `app/src/androidTest/kotlin/com/michaelzhou/viewdemo/**` | Espresso UI 测试（LoginActivityTest、TodoActivityTest） |

- Data flow: `Activity -> ViewModel (LiveData) -> Dao -> Room`, views bound via XML layouts.
- Commands: `./gradlew test`, `./gradlew connectedAndroidTest`, `./gradlew assembleDebug`.
- Boundary: two-screen demo app; login is local validation only (no backend).
