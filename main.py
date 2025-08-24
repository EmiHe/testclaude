import argparse, time, yaml, sys
from appium import webdriver
from appium.options.android import UiAutomator2Options
from utils import (
    click_first, find_first,
    android_scroll_list, horiz_scroll_until_visible, scroll_until_visible
)

APP_PKG = "com.tencent.mp"
# 这个 Activity 是你之前给的登录/主入口。即使跳到这儿，也能再点“已发表”进入列表
ENTRY_ACTIVITY = "com.tencent.mp.feature.login.ui.EmailLoginActivity"

def load_yaml(path):
    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def build_driver(server_url, caps):
    options = UiAutomator2Options().load_capabilities(caps)
    return webdriver.Remote(command_executor=server_url, options=options)

# ---------------- 守护：回到“订阅号助手 / 已发表列表” ----------------
def guard_back_to_published(driver, locs, dry: bool, max_steps: int = 3):
    """
    强力守护：无论当前在哪（包括桌面），都把你带回“已发表列表”。
    不使用 back，避免误退到桌面。
    """
    for step in range(max_steps):
        try:
            cur_pkg = driver.current_package
            cur_act = driver.current_activity
        except Exception:
            cur_pkg, cur_act = None, None

        print(f"[*] 守护步骤 {step+1}/{max_steps}：当前 {cur_pkg}/{cur_act}")

        # 1) 不在订阅号助手 → 直接拉回前台（或启动）
        if cur_pkg != APP_PKG:
            print("[*] 不在订阅号助手，拉回应用…")
            if not dry:
                try:
                    driver.activate_app(APP_PKG)
                except Exception:
                    # activate_app 失败就直接 start_activity
                    driver.start_activity(APP_PKG, ENTRY_ACTIVITY)
            else:
                print(f"[DRY] activate_app({APP_PKG}) or start_activity({APP_PKG}, {ENTRY_ACTIVITY})")
            time.sleep(0.8)
            continue

        # 2) 已经在 App：先看是否已经是“已发表列表”
        try:
            # 列表第一条存在 → 认为在已发表列表
            _ = find_first(driver, locs["first_article_cell"], timeout=2)
            print("[*] 已在‘已发表’列表。")
            return
        except Exception:
            pass

        # 3) 列表未就绪：尝试点击“已发表”入口 Tab
        try:
            print("[*] 尝试点击‘已发表’入口…")
            click_first(driver, locs["enter_published"], timeout=2, dry_run=dry, label="enter_published")
            time.sleep(0.8)
            # 再次验证
            _ = find_first(driver, locs["first_article_cell"], timeout=2)
            print("[*] 已进入‘已发表’列表。")
            return
        except Exception:
            print("[*] ‘已发表’入口未命中，直接启动入口 Activity 再试…")
            if not dry:
                driver.start_activity(APP_PKG, ENTRY_ACTIVITY)
            else:
                print(f"[DRY] start_activity({APP_PKG}, {ENTRY_ACTIVITY})")
            time.sleep(0.8)
            # 下轮循环会再次尝试点击入口

    # 超过步数仍未就绪，抛出以触发上层滑动到下一屏或终止
    raise RuntimeError("守护回到‘已发表’列表失败：请检查 locators.yaml 的 enter_published/first_article_cell。")

# ---------------- 删除一篇逻辑（不再做任何 back 操作） ----------------
def delete_one_post(driver, locs, dry):
    print("[*] 打开列表第一篇文章…")
    click_first(driver, locs["first_article_cell"], timeout=8, dry_run=dry, label="first_article_cell")
    time.sleep(0.4)

    # 路径 1：菜单→（横向左滑）→ 删除
    try:
        print("[*] 打开更多菜单…")
        click_first(driver, locs["post_more_btn"], timeout=8, dry_run=dry, label="post_more_btn")
        time.sleep(0.3)

        print("[*] 寻找‘删除’（底部面板内向左滑动）…")
        el = horiz_scroll_until_visible(
            driver,
            target_candidates=locs["menu_delete_item"],
            container_candidates=locs.get("bottom_sheet_horiz", []) or locs.get("bottom_sheet", []),
            max_swipes=6, pause_ms=250, dry_run=dry,
        )
        if dry:
            print(f"[DRY] Click menu_delete_item -> {el}")
        else:
            el.click()
        time.sleep(0.3)

        print("[*] 确认删除…")
        click_first(driver, locs["confirm_delete_btn"], timeout=8, dry_run=dry, label="confirm_delete_btn")
        time.sleep(1.0)

        # 删除完不做 back；直接强力守护回到列表（防止到了桌面/其他页）
        print("[*] 删除完成，强力守护回到‘已发表’列表…")
        guard_back_to_published(driver, locs, dry)
        return
    except Exception as e:
        print(f"[!] 通过‘更多’路径未命中：{e}，准备走长按兜底")

    # 路径 2：长按列表卡片 → 删除
    # 这里我们不依赖 card.id，避免偶发无效引用
    print("[*] 返回列表并长按第一条（兜底）…")
    guard_back_to_published(driver, locs, dry)
    if not dry:
        # 再次获取第一条元素，执行长按手势
        card = click_first(driver, locs["first_article_cell"], timeout=5, dry_run=True, label="first_article_cell")
        try:
            driver.execute_script("mobile: longClickGesture", {"elementId": card.id, "duration": 800})
        except Exception:
            # 极端兜底：在第一条的大致区域长按（坐标法）
            loc = card.location; size = card.size
            x = int(loc["x"] + size["width"] * 0.5)
            y = int(loc["y"] + size["height"] * 0.5)
            driver.execute_script("mobile: longClickGesture", {"x": x, "y": y, "duration": 800})
    else:
        print("[DRY] longClick on first_article_cell")

    time.sleep(0.4)
    try:
        click_first(driver, locs["menu_delete_item"], timeout=2, dry_run=dry, label="menu_delete_item")
    except Exception:
        print("[*] 上下文菜单未直接出现‘删除’，尝试横滑/上滑…")
        try:
            el2 = horiz_scroll_until_visible(
                driver,
                target_candidates=locs["menu_delete_item"],
                container_candidates=locs.get("context_menu_horiz", []) or locs.get("bottom_sheet_horiz", []),
                max_swipes=4, pause_ms=200, dry_run=dry,
            )
            if dry:
                print(f"[DRY] Click menu_delete_item -> {el2}")
            else:
                el2.click()
        except Exception:
            el3 = scroll_until_visible(
                driver,
                target_candidates=locs["menu_delete_item"],
                container_candidates=locs.get("bottom_sheet", []),
                max_swipes=2, pause_ms=200, dry_run=dry,
            )
            if dry:
                print(f"[DRY] Click menu_delete_item -> {el3}")
            else:
                el3.click()

    time.sleep(0.3)
    print("[*] 确认删除…")
    click_first(driver, locs["confirm_delete_btn"], timeout=8, dry_run=dry, label="confirm_delete_btn")
    time.sleep(1.0)

    print("[*] 删除完成，强力守护回到‘已发表’列表…")
    guard_back_to_published(driver, locs, dry)

# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--locators", default="locators.yaml")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要执行的点击，不真正操作")
    ap.add_argument("--max-delete", type=int, default=None, help="最大删除数（覆盖配置文件）")
    args = ap.parse_args()

    cfg = load_yaml(args.config)
    locs = load_yaml(args.locators)

    dry = args.dry_run or cfg["run"].get("dry_run", False)
    print(f"[*] 当前模式：{'DRY-RUN（演练不点击）' if dry else 'LIVE（真实点击）'}")
    max_delete = args.max_delete or cfg["run"].get("max_delete", 100)
    stop_on_error = cfg["run"].get("stop_on_error", True)

    server_url = cfg["server"]["url"]
    caps = cfg["capabilities"]

    print("[*] 启动会话…")
    driver = build_driver(server_url, caps)

    try:
        # 会话开始就拉回到“已发表”列表
        guard_back_to_published(driver, locs, dry)

        swipe_iter = android_scroll_list(
            driver,
            max_swipes=cfg["run"].get("scroll_max_swipes", 50),
            pause_ms=cfg["run"].get("scroll_pause_ms", 600),
            dry_run=dry,
        )

        deleted = 0
        while deleted < max_delete:
            try:
                delete_one_post(driver, locs, dry)
                deleted += 1
                print(f"[✓] 已删除：{deleted}")
                time.sleep(0.6)
            except Exception as e:
                print(f"[!] 本轮失败：{e}")
                # 尝试下滑到更多
                try:
                    swipes_done = next(swipe_iter)
                    print(f"[*] 下滑寻找更多（第 {swipes_done} 次）…")
                except StopIteration:
                    print("[*] 已滑到列表底部，结束。")
                    break

            # 每轮末尾再守护一次，避免偶发跳桌面
            guard_back_to_published(driver, locs, dry)

        print(f"[*] 任务完成，共计删除：{deleted}")
    except Exception as e:
        print(f"[FATAL] 执行失败：{e}")
        if stop_on_error:
            sys.exit(1)
    finally:
        try:
            driver.quit()
        except Exception:
            pass

if __name__ == "__main__":
    main()