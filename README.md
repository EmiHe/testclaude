# 订阅号助手（或任意 Android 应用）批量删除“已发表文章”自动化模板

> 基于 Appium + UIAutomator2 的**可配置**脚本。你只需补充包名/首启动 Activity 以及界面元素的定位，即可批量执行删除操作。
>
> **适用场景**：你拥有对应账号的合法访问权，仅用于删除你自己账号下已发布内容。请先备份，谨慎操作。

---

## 一、环境准备

1. **安装依赖**
   ```bash
   # Python 3.9+
   python -m venv .venv && source .venv/bin/activate  # Windows 用 .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **安装 Appium Server**
   - Node.js 18+
   ```bash
   npm install -g appium
   appium driver install uiautomator2
   appium  # 启动服务，默认 http://127.0.0.1:4723
   ```

3. **Android 设备准备**
   - 开启开发者模式与 USB 调试
   - 用 `adb devices` 确认已连接
   - **确保你已登录目标 App（订阅号助手）**，并能在 App 里手动完成“进入已发表 -> 删除”的一轮操作。

4. **确认包名与首 Activity**
   - 连接手机，启动目标 App 后执行：
     ```bash
     adb shell dumpsys window | grep -E "mCurrentFocus|mFocusedApp"
     ```
   - 或：
     ```bash
     adb shell "dumpsys activity top | grep ACTIVITY -A 1"
     ```
   - 将得到的 **package** 与 **activity** 写入 `config.yaml`。

---

## 二、配置

1. 复制示例配置：
   ```bash
   cp config.sample.yaml config.yaml
   cp locators.sample.yaml locators.yaml
   ```

2. 编辑 `config.yaml`：
   - `appPackage` / `appActivity`：填入你从 adb 获取的实际值
   - 其余按需调整（如 `noReset: true` 保留登录态）

3. 编辑 `locators.yaml`：
   - 根据你设备上的 UI 文案/结构，调整定位。
   - 建议先用 **Appium Inspector** 连上真机，获取稳定的 `resource-id`/`accessibility-id`，优先少用 XPath。

---

## 三、运行

- 先启动 Appium：`appium`
- 另开终端运行脚本：
  ```bash
  python main.py --dry-run      # 仅打印将要点击的元素（安全演练）
  python main.py                # 真正执行删除
  ```

> 脚本默认每次只删一篇，然后返回列表，再继续；若没有更多可删的文章，会自动结束。

---

## 四、关键思路（可按需自定义）

- 通过 `locators.yaml` 抽象“入口按钮”、“已发表入口”、“文章卡片”、“更多/删除菜单”、“确认对话框”等控件。
- 使用 **显式等待** + 多策略兜底（resource-id / text / xpath）。
- 通过列表页**向下滑动**寻找更多文章；删除后自动回到列表继续。
- 提供 `--dry-run`、`--max-delete`、`--stop_on_error` 等安全参数。

---

## 五、iOS 提示（可选）

- iOS 第三方 App 自动化通常需要 **XCUITest**（开发者证书、真机签名），不如 Android 易用。
- 若必须 iOS，请改用 `platformName: iOS` 能力并配置 `bundleId`，再用 Appium Inspector 获取元素；逻辑与本仓库类似，但实际接入成本较高。

---

## 六、免责声明

- 使用前请确认符合 **应用服务条款** 与 **平台规范**。本脚本仅供你管理**自己账号**的内容。
- 删除操作**不可逆**，请先备份。
