import time
from typing import List, Dict, Tuple, Optional
from appium.webdriver.webdriver import WebDriver
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

Locator = Dict[str, str]

def _by_value(locator: Locator) -> Tuple[str, str]:
    if "resource_id" in locator:
        return (AppiumBy.ID, locator["resource_id"])
    if "access_id" in locator:
        return (AppiumBy.ACCESSIBILITY_ID, locator["access_id"])
    if "text" in locator:
        return (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{locator["text"]}")')
    if "text_contains" in locator:
        return (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{locator["text_contains"]}")')
    if "xpath" in locator:
        return (AppiumBy.XPATH, locator["xpath"])
    raise ValueError(f"Unsupported locator: {locator}")

def _presence(driver: WebDriver, by: str, val: str, timeout: int):
    return WebDriverWait(driver, timeout).until(EC.presence_of_element_located((by, val)))

def find_first(driver: WebDriver, candidates: List[Locator], timeout: int = 6):
    last_err = None
    for loc in candidates:
        by, val = _by_value(loc)
        try:
            return _presence(driver, by, val, timeout)
        except Exception as e:
            last_err = e
    if last_err:
        raise last_err
    raise RuntimeError("No locator candidates provided.")

def click_first(driver: WebDriver, candidates: List[Locator], timeout: int = 6, dry_run: bool=False, label: str=""):
    el = find_first(driver, candidates, timeout)
    if dry_run:
        print(f"[DRY] Click {label or 'element'} -> {el}")
        return el
    el.click()
    return el

def safe_back(driver: WebDriver, locators: List[Locator], dry_run: bool=False):
    try:
        click_first(driver, locators, timeout=2, dry_run=dry_run, label="back_btn")
    except Exception:
        if dry_run:
            print("[DRY] driver.back()")
        else:
            driver.back()

# —— 列表页向下找更多（干跑时不真实滑动）
def android_scroll_list(driver: WebDriver, max_swipes=20, pause_ms=500, dry_run: bool=False):
    size = driver.get_window_size()
    x = size['width'] * 0.5
    start_y = size['height'] * 0.72
    end_y = size['height'] * 0.28
    for i in range(max_swipes):
        if dry_run:
            print(f"[DRY] swipe {i+1} from ({int(x)},{int(start_y)}) to ({int(x)},{int(end_y)})")
        else:
            driver.swipe(x, start_y, x, end_y, 500)
        time.sleep(pause_ms/1000.0)
        yield i+1

# === 辅助：元素几何 ===
def _get_rect(el):
    loc = el.location
    size = el.size
    x1, y1 = int(loc["x"]), int(loc["y"])
    x2, y2 = x1 + int(size["width"]), y1 + int(size["height"])
    return x1, y1, x2, y2

def _center_y(el) -> int:
    x1, y1, x2, y2 = _get_rect(el)
    return (y1 + y2) // 2

# === 找多个候选元素，并选“最靠下”的那个（第二行/最后一行） ===
def find_all_candidates(driver: WebDriver, candidates: List[Locator]) -> List:
    found = []
    for loc in candidates:
        by, val = _by_value(loc)
        try:
            els = driver.find_elements(by, val)
            if els:
                found.extend(els)
        except Exception:
            pass
    return found

def pick_lowest_element(els: List):
    if not els:
        return None
    # 选择 centerY 最大（屏幕更靠下）的元素
    return max(els, key=_center_y)

# === 元素内横向滑动（左/右） ===
def swipe_left_in_el(driver: WebDriver, el, y_ratio=0.5, start_x_ratio=0.85, end_x_ratio=0.15, duration=450, dry_run=False):
    x1, y1, x2, y2 = _get_rect(el)
    y = int(y1 + (y2 - y1) * y_ratio)
    sx = int(x1 + (x2 - x1) * start_x_ratio)
    ex = int(x1 + (x2 - x1) * end_x_ratio)
    if dry_run:
        print(f"[DRY] swipe LEFT in element from ({sx},{y}) to ({ex},{y})")
    else:
        driver.swipe(sx, y, ex, y, duration)

def swipe_right_in_el(driver: WebDriver, el, y_ratio=0.5, start_x_ratio=0.15, end_x_ratio=0.85, duration=450, dry_run=False):
    x1, y1, x2, y2 = _get_rect(el)
    y = int(y1 + (y2 - y1) * y_ratio)
    sx = int(x1 + (x2 - x1) * start_x_ratio)
    ex = int(x1 + (x2 - x1) * end_x_ratio)
    if dry_run:
        print(f"[DRY] swipe RIGHT in element from ({sx},{y}) to ({ex},{y})")
    else:
        driver.swipe(sx, y, ex, y, duration)

# === 元素内纵向轻滑（兜底） ===
def swipe_up_in_el(driver: WebDriver, el, start_ratio=0.85, end_ratio=0.35, x_ratio=0.5, duration=500, dry_run=False):
    x1, y1, x2, y2 = _get_rect(el)
    x = int(x1 + (x2 - x1) * x_ratio)
    sy = int(y1 + (y2 - y1) * start_ratio)
    ey = int(y1 + (y2 - y1) * end_ratio)
    if dry_run:
        print(f"[DRY] swipe UP in element from ({x},{sy}) to ({x},{ey})")
    else:
        driver.swipe(x, sy, x, ey, duration)

# === 在容器内“向左横滑直到目标可见”（自动选择最靠下的容器） ===
def horiz_scroll_until_visible(
    driver: WebDriver,
    target_candidates: List[Locator],
    container_candidates: List[Locator] = None,
    max_swipes: int = 6,
    pause_ms: int = 250,
    dry_run: bool = False,
):
    last_err = None
    container_el = None

    # 优先直接找目标
    try:
        return find_first(driver, target_candidates, timeout=1)
    except Exception as e:
        last_err = e

    # 若提供了容器候选：找出所有容器并选“最靠下”的一个（第二行/最后一行）
    if container_candidates:
        all_containers = find_all_candidates(driver, container_candidates)
        if all_containers:
            container_el = pick_lowest_element(all_containers)
            if dry_run:
                x1, y1, x2, y2 = _get_rect(container_el)
                print(f"[DRY] selected container (lowest) rect=({x1},{y1},{x2},{y2}) from {len(all_containers)} candidates")

    # 左滑多次尝试
    for _ in range(max_swipes):
        if container_el:
            swipe_left_in_el(driver, container_el, dry_run=dry_run)
        else:
            # 整屏兜底（不推荐，但保命）
            size = driver.get_window_size()
            y = int(size["height"] * 0.85)
            sx, ex = int(size["width"] * 0.85), int(size["width"] * 0.15)
            if dry_run:
                print(f"[DRY] swipe LEFT on screen from ({sx},{y}) to ({ex},{y})")
            else:
                driver.swipe(sx, y, ex, y, 450)

        time.sleep(pause_ms / 1000.0)
        try:
            return find_first(driver, target_candidates, timeout=1)
        except Exception as e:
            last_err = e

    # 右滑微调两次（部分分页型面板需要回弹）
    for _ in range(2):
        if container_el:
            swipe_right_in_el(driver, container_el, dry_run=dry_run)
        time.sleep(pause_ms / 1000.0)

    raise last_err or RuntimeError("Target not found after horizontal scrolling.")

# === 纵向轻滑直到可见（备用） ===
def scroll_until_visible(
    driver: WebDriver,
    target_candidates: List[Locator],
    container_candidates: List[Locator] = None,
    max_swipes: int = 3,
    pause_ms: int = 250,
    dry_run: bool = False,
):
    last_err = None
    container_el = None

    try:
        return find_first(driver, target_candidates, timeout=1)
    except Exception as e:
        last_err = e

    if container_candidates:
        # 同理，选择最靠下的容器再做纵向滑动（一般用不着，但保持一致）
        all_containers = find_all_candidates(driver, container_candidates)
        if all_containers:
            container_el = pick_lowest_element(all_containers)

    for _ in range(max_swipes):
        if container_el:
            swipe_up_in_el(driver, container_el, dry_run=dry_run)
        time.sleep(pause_ms / 1000.0)
        try:
            return find_first(driver, target_candidates, timeout=1)
        except Exception as e:
            last_err = e

    raise last_err or RuntimeError("Target not found after vertical scrolling.")