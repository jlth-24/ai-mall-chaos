import pygame
import random
import math
import sys
import heapq

# --- إعدادات الشاشة والشبكة ---
WIDTH, HEIGHT = 1140, 680
MALL_WIDTH = 780
CELL_SIZE = 20
COLS = MALL_WIDTH // CELL_SIZE   # 39 عمود
ROWS = HEIGHT // CELL_SIZE       # 34 صف
FPS = 60

# لوحة الألوان
BG_MALL = (241, 245, 249)
BG_PANEL = (15, 23, 42)
CARD_BG = (30, 41, 59)
TEXT_WHITE = (248, 250, 252)
TEXT_MUTED = (148, 163, 184)
TEXT_DARK = (30, 41, 59)

ACCENT_BLUE = (56, 189, 248)     # زبون عادي
ACCENT_GOLD = (250, 204, 21)     # زبون مستعجل (Express)
ACCENT_PURPLE = (192, 132, 252)  # زبون عربية مليانة (Bulk)
ACCENT_GREEN = (34, 197, 94)
ACCENT_RED = (239, 68, 68)
ACCENT_ORANGE = (249, 115, 22)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("CS313 AI Project: Smart Mall Crowd & Queue Simulator")
clock = pygame.time.Clock()

font_title = pygame.font.SysFont("segoeui", 21, bold=True)
font_sub = pygame.font.SysFont("segoeui", 15, bold=True)
font_body = pygame.font.SysFont("segoeui", 13)
font_small = pygame.font.SysFont("segoeui", 11, bold=True)

# تعريف أماكن الرفوف كعوائق (Obstacles)
SHELVES = [
    pygame.Rect(85 + 0 * 175, 110, 115, 40),
    pygame.Rect(85 + 1 * 175, 110, 115, 40),
    pygame.Rect(85 + 2 * 175, 110, 115, 40),
    pygame.Rect(85 + 3 * 175, 110, 115, 40),
]


def build_obstacle_grid():
    """بناء شبكة العوائق للخوارزمية A*"""
    grid = [[False for _ in range(COLS)] for _ in range(ROWS)]
    for r in range(ROWS):
        for c in range(COLS):
            cell_rect = pygame.Rect(c * CELL_SIZE, r * CELL_SIZE, CELL_SIZE, CELL_SIZE)
            if c == 0 or c == COLS - 1 or r == 0:
                grid[r][c] = True
            for shelf in SHELVES:
                if cell_rect.colliderect(shelf.inflate(8, 8)):
                    grid[r][c] = True
    return grid


OBSTACLE_GRID = build_obstacle_grid()


def nearest_walkable(col, row):
    """إيجاد أقرب خلية متاحة للمشي في حال كانت النقطة داخل عائق"""
    col = max(1, min(COLS - 2, col))
    row = max(1, min(ROWS - 2, row))
    if not OBSTACLE_GRID[row][col]:
        return (col, row)
    for radius in range(1, 10):
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                nr, nc = row + dr, col + dc
                if 1 <= nr < ROWS - 1 and 1 <= nc < COLS - 1 and not OBSTACLE_GRID[nr][nc]:
                    return (nc, nr)
    return (col, row)


def astar_path(start_px, goal_px, crowd_grid, ai_mode):
    """خوارزمية Crowd-Aware A* لتفادي الرفوف والتكدس في الممرات"""
    sc, sr = nearest_walkable(int(start_px[0] // CELL_SIZE), int(start_px[1] // CELL_SIZE))
    gc, gr = nearest_walkable(int(goal_px[0] // CELL_SIZE), int(goal_px[1] // CELL_SIZE))

    if (sc, sr) == (gc, gr):
        return [goal_px]

    open_set = []
    heapq.heappush(open_set, (0.0, (sc, sr)))
    came_from = {}
    g_score = {(sc, sr): 0.0}

    neighbors = [
        (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)
    ]

    while open_set:
        _, current = heapq.heappop(open_set)
        if current == (gc, gr):
            path = [goal_px]
            while current in came_from:
                cx = current[0] * CELL_SIZE + CELL_SIZE // 2
                cy = current[1] * CELL_SIZE + CELL_SIZE // 2
                path.append((cx, cy))
                current = came_from[current]
            path.reverse()
            return path[1:] if len(path) > 1 else path

        cc, cr = current
        for dc, dr, step_cost in neighbors:
            nc, nr = cc + dc, cr + dr
            if not (1 <= nc < COLS - 1 and 1 <= nr < ROWS - 1):
                continue
            if OBSTACLE_GRID[nr][nc]:
                continue
            if dc != 0 and dr != 0 and (OBSTACLE_GRID[cr][nc] or OBSTACLE_GRID[nr][cc]):
                continue

            crowd_penalty = (crowd_grid[nr][nc] * 3.5) if ai_mode else 0.0
            tentative_g = g_score[current] + step_cost + crowd_penalty

            if tentative_g < g_score.get((nc, nr), float("inf")):
                came_from[(nc, nr)] = current
                g_score[(nc, nr)] = tentative_g
                h = math.hypot(gc - nc, gr - nr)
                heapq.heappush(open_set, (tentative_g + h, (nc, nr)))

    return [goal_px]


class Cashier:
    def __init__(self, idx, x, y, is_express=False):
        self.idx = idx
        self.x = x
        self.y = y
        self.is_express = is_express
        self.is_open = not is_express
        self.is_broken = False
        self.queue = []
        self.scan_timer = 0.0
        self.scan_speed = 0.45
        self.rect = pygame.Rect(self.x - 55, self.y - 22, 110, 44)

    def estimated_wait_time(self):
        if not self.is_open or self.is_broken:
            return float("inf")
        total_items = sum(s.items for s in self.queue)
        greeting_overhead = len(self.queue) * 1.2
        return (total_items * self.scan_speed) + greeting_overhead

    def update(self, dt, stats):
        if not self.is_open or self.is_broken or not self.queue:
            self.scan_timer = 0.0
            return

        front_shopper = self.queue[0]
        dist = math.hypot(front_shopper.x - self.x, front_shopper.y - (self.y - 48))
        if dist < 14:
            self.scan_timer += dt
            if self.scan_timer >= self.scan_speed:
                self.scan_timer = 0.0
                front_shopper.items -= 1
                if front_shopper.items <= 0:
                    self.queue.pop(0)
                    front_shopper.state = "LEAVING_HAPPY"
                    stats["served"] += 1
                    stats["total_wait"] += front_shopper.wait_time

    def draw(self, surface):
        if self.is_broken:
            pygame.draw.rect(surface, ACCENT_RED, self.rect, border_radius=8)
            pygame.draw.rect(surface, (127, 29, 29), self.rect, 2, border_radius=8)
            lbl = font_small.render(f"C#{self.idx + 1} BROKEN!", True, TEXT_WHITE)
            sub = font_small.render("Click to Fix", True, TEXT_WHITE)
            surface.blit(lbl, lbl.get_rect(center=(self.x, self.y - 7)))
            surface.blit(sub, sub.get_rect(center=(self.x, self.y + 9)))
            return

        if not self.is_open:
            pygame.draw.rect(surface, (203, 213, 225), self.rect, border_radius=8)
            pygame.draw.rect(surface, (148, 163, 184), self.rect, 2, border_radius=8)
            lbl = font_small.render("EXPRESS CLOSED", True, (100, 116, 139))
            surface.blit(lbl, lbl.get_rect(center=self.rect.center))
            return

        color = ACCENT_GOLD if self.is_express else (15, 23, 42)
        txt_col = TEXT_DARK if self.is_express else TEXT_WHITE
        pygame.draw.rect(surface, color, self.rect, border_radius=8)

        title = "EXPRESS <=3" if self.is_express else f"CASHIER #{self.idx + 1}"
        lbl = font_small.render(title, True, txt_col)
        surface.blit(lbl, lbl.get_rect(center=(self.x, self.y - 7)))

        wait_sec = self.estimated_wait_time()
        sub = font_small.render(f"Est: {wait_sec:.1f}s", True, txt_col)
        surface.blit(sub, sub.get_rect(center=(self.x, self.y + 9)))

        if self.queue and self.scan_timer > 0:
            prog = min(1.0, self.scan_timer / self.scan_speed)
            pygame.draw.rect(surface, ACCENT_GREEN,
                             (self.rect.x + 8, self.rect.bottom + 4, int((self.rect.w - 16) * prog), 5),
                             border_radius=3)


class Shopper:
    def __init__(self, shopper_type=None):
        self.x = float(random.randint(70, MALL_WIDTH - 70))
        self.y = 42.0
        if shopper_type is None:
            shopper_type = random.choices(["NORMAL", "FLASH", "BULK"], weights=[0.5, 0.3, 0.2])[0]

        self.type = shopper_type
        if self.type == "FLASH":
            self.items = random.randint(1, 2)
            self.max_patience = 14.5
            self.speed = 160.0
            self.color = ACCENT_GOLD
        elif self.type == "BULK":
            self.items = random.randint(7, 10)
            self.max_patience = 35.0
            self.speed = 100.0
            self.color = ACCENT_PURPLE
        else:
            self.items = random.randint(3, 5)
            self.max_patience = 24.0
            self.speed = 130.0
            self.color = ACCENT_BLUE

        self.patience = self.max_patience
        self.state = "SHOPPING"
        self.shop_timer = random.uniform(1.4, 3.6)

        shelf = random.choice(SHELVES)
        self.target_x = float(shelf.centerx + random.randint(-40, 40))
        self.target_y = float(shelf.bottom + random.randint(25, 65))
        self.path = []
        self.repath_timer = 0.0
        self.assigned_cashier = None
        self.wait_time = 0.0

    def follow_path(self, final_x, final_y, dt, crowd_grid, ai_mode):
        dist_final = math.hypot(final_x - self.x, final_y - self.y)
        if dist_final < 38:
            self.path = []
            self.step_towards(final_x, final_y, dt)
            return

        self.repath_timer -= dt
        if not self.path or self.repath_timer <= 0:
            self.repath_timer = 0.55 if ai_mode else 1.5
            self.path = astar_path((self.x, self.y), (final_x, final_y), crowd_grid, ai_mode)

        if self.path:
            wx, wy = self.path[0]
            if math.hypot(wx - self.x, wy - self.y) < 10:
                self.path.pop(0)
            if self.path:
                self.step_towards(self.path[0][0], self.path[0][1], dt)
            else:
                self.step_towards(final_x, final_y, dt)

    def step_towards(self, tx, ty, dt):
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        if dist > 1.5:
            step = min(dist, self.speed * dt)
            self.x += (dx / dist) * step
            self.y += (dy / dist) * step

    def update(self, dt, cashiers, ai_mode, stats, logs, crowd_grid):
        if self.state == "SHOPPING":
            self.follow_path(self.target_x, self.target_y, dt, crowd_grid, ai_mode)
            self.shop_timer -= dt
            if self.shop_timer <= 0:
                self.state = "QUEUING"
                self.assigned_cashier = self.pick_cashier(cashiers, ai_mode, logs, crowd_grid)
                self.assigned_cashier.queue.append(self)

        elif self.state == "QUEUING":
            self.wait_time += dt
            self.patience -= dt

            if self.patience <= 0:
                if self.assigned_cashier and self in self.assigned_cashier.queue:
                    self.assigned_cashier.queue.remove(self)
                self.state = "LEAVING_ANGRY"
                stats["angry"] += 1
                logs.insert(0, f"[LOST] {self.type} shopper left angry!")
                return

            # حماية إضافية تضمن عدم حدوث خطأ إذا تغير طابور الزبون فجأة
            if not self.assigned_cashier or self not in self.assigned_cashier.queue:
                self.assigned_cashier = self.pick_cashier(cashiers, ai_mode, logs, crowd_grid, silent=True)
                self.assigned_cashier.queue.append(self)

            idx = self.assigned_cashier.queue.index(self)
            slot_x = float(self.assigned_cashier.x)
            slot_y = float(self.assigned_cashier.y - 48 - (idx * 32))
            self.follow_path(slot_x, slot_y, dt, crowd_grid, ai_mode)

        elif self.state in ("LEAVING_HAPPY", "LEAVING_ANGRY"):
            exit_x = MALL_WIDTH - 40 if self.state == "LEAVING_HAPPY" else 40
            self.step_towards(exit_x, HEIGHT + 30, dt)

    def pick_cashier(self, cashiers, ai_mode, logs, crowd_grid, silent=False):
        healthy_open = [c for c in cashiers if c.is_open and not c.is_broken]
        if not healthy_open:
            healthy_open = [cashiers[0]]

        if not ai_mode:
            regulars = [c for c in healthy_open if not c.is_express] or healthy_open
            chosen = min(regulars, key=lambda c: len(c.queue) + math.hypot(c.x - self.x, c.y - self.y) * 0.002)
            self.path = astar_path((self.x, self.y), (chosen.x, chosen.y - 48), crowd_grid, False)
            return chosen
        else:
            valid = [c for c in healthy_open if not (c.is_express and self.items > 3)] or healthy_open

            def ai_heuristic(c):
                walk_time = math.hypot(c.x - self.x, c.y - self.y) / self.speed
                return c.estimated_wait_time() + walk_time

            chosen = min(valid, key=ai_heuristic)
            self.path = astar_path((self.x, self.y), (chosen.x, chosen.y - 48), crowd_grid, True)
            if chosen.is_express and not silent:
                logs.insert(0, f"[AI ROUTE] Fast-tracked {self.items}-item shopper!")
            return chosen

    def draw(self, surface, ai_mode):
        if ai_mode and self.state == "QUEUING" and len(self.path) > 1:
            pts = [(int(self.x), int(self.y))] + [(int(px), int(py)) for px, py in self.path]
            pygame.draw.lines(surface, (125, 211, 252), False, pts, 2)

        col = ACCENT_RED if self.state == "LEAVING_ANGRY" else self.color
        pygame.draw.circle(surface, col, (int(self.x), int(self.y)), 13)
        pygame.draw.circle(surface, TEXT_DARK, (int(self.x), int(self.y)), 13, 2)

        item_lbl = font_small.render(str(self.items), True, TEXT_DARK if col != ACCENT_RED else TEXT_WHITE)
        surface.blit(item_lbl, item_lbl.get_rect(center=(int(self.x), int(self.y))))

        if self.state == "QUEUING":
            ratio = max(0.0, self.patience / self.max_patience)
            bar_col = ACCENT_GREEN if ratio > 0.5 else (ACCENT_GOLD if ratio > 0.25 else ACCENT_RED)
            pygame.draw.rect(surface, (203, 213, 225), (self.x - 13, self.y - 21, 26, 4))
            pygame.draw.rect(surface, bar_col, (self.x - 13, self.y - 21, int(26 * ratio), 4))


def compute_crowd_grid(shoppers):
    """حساب كثافة الزباين في كل خلية لتوجيه A* بعيداً عن الزحمة"""
    grid = [[0 for _ in range(COLS)] for _ in range(ROWS)]
    for s in shoppers:
        if s.state in ("LEAVING_HAPPY", "LEAVING_ANGRY"):
            continue
        c = max(0, min(COLS - 1, int(s.x // CELL_SIZE)))
        r = max(0, min(ROWS - 1, int(s.y // CELL_SIZE)))
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nr, nc = r + dr, c + dc
                if 0 <= nr < ROWS and 0 <= nc < COLS:
                    grid[nr][nc] += 1 if (dr == 0 and dc == 0) else 0.4
    return grid


def handle_cashier_breakdown(cashier, cashiers, ai_mode, logs, crowd_grid):
    """معالجة تعطل كاشير بالماوس وإعادة التوجيه"""
    if cashier.is_express:
        logs.insert(0, "[INFO] Click Cashiers #1-#3 to test faults.")
        return

    if not cashier.is_broken:
        healthy_regs = [c for c in cashiers[:3] if not c.is_broken]
        if len(healthy_regs) <= 1:
            logs.insert(0, "[WARN] At least 1 main cashier must stay up!")
            return

        cashier.is_broken = True
        displaced = list(cashier.queue)
        cashier.queue.clear()

        if not displaced:
            logs.insert(0, f"[FAULT] Cashier #{cashier.idx + 1} went offline.")
            return

        if ai_mode:
            if not cashiers[3].is_open:
                cashiers[3].is_open = True
            for s in displaced:
                new_c = s.pick_cashier(cashiers, True, logs, crowd_grid, silent=True)
                s.assigned_cashier = new_c
                new_c.queue.append(s)
            logs.insert(0, f"[AI RECOVERY] C#{cashier.idx+1} down -> Rerouted {len(displaced)}!")
        else:
            healthy_regs = [c for c in cashiers[:3] if not c.is_broken]
            nearest = min(healthy_regs, key=lambda c: abs(c.x - cashier.x))
            for s in displaced:
                s.assigned_cashier = nearest
                nearest.queue.append(s)
            logs.insert(0, f"[FAULT] C#{cashier.idx+1} down -> Dumped to C#{nearest.idx+1}!")
    else:
        cashier.is_broken = False
        logs.insert(0, f"[FIXED] Cashier #{cashier.idx + 1} back online.")


def draw_mall_environment(surface, show_heatmap, crowd_grid):
    surface.fill(BG_MALL)

    if show_heatmap:
        heat_surf = pygame.Surface((MALL_WIDTH, HEIGHT), pygame.SRCALPHA)
        for r in range(ROWS):
            for c in range(COLS):
                density = crowd_grid[r][c]
                if density > 0.2:
                    alpha = min(145, int(density * 55))
                    col = (239, 68, 68, alpha) if density >= 1.5 else (245, 158, 11, alpha)
                    pygame.draw.rect(heat_surf, col, (c * CELL_SIZE, r * CELL_SIZE, CELL_SIZE, CELL_SIZE))
        surface.blit(heat_surf, (0, 0))

    shelf_colors = [(99, 102, 241), (20, 184, 166), (244, 63, 94), (245, 158, 11)]
    for i, rect in enumerate(SHELVES):
        pygame.draw.rect(surface, shelf_colors[i], rect, border_radius=8)
        lbl = font_small.render(f"AISLE {i + 1}", True, TEXT_WHITE)
        surface.blit(lbl, lbl.get_rect(center=rect.center))

    pygame.draw.line(surface, (203, 213, 225), (30, 562), (MALL_WIDTH - 30, 562), 2)
    surface.blit(font_small.render("CHECKOUT ZONE (Click any Cashier to Break/Fix)", True, (100, 116, 139)), (35, 568))


def draw_benchmark_overlay(surface, trad_res, ai_res):
    """رسم بياني مقارن مدمج يعرض نتائج التجربة العادلة"""
    overlay = pygame.Surface((MALL_WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((15, 23, 42, 225))
    surface.blit(overlay, (0, 0))

    box = pygame.Rect(65, 65, MALL_WIDTH - 130, HEIGHT - 130)
    pygame.draw.rect(surface, CARD_BG, box, border_radius=14)
    pygame.draw.rect(surface, ACCENT_BLUE, box, 2, border_radius=14)

    title = font_title.render("BENCHMARK COMPARISON (Same Seed & Faults)", True, TEXT_WHITE)
    surface.blit(title, title.get_rect(center=(box.centerx, box.y + 38)))

    sub = font_body.render("Saved chart as 'benchmark_chart.png' | Press [R] or [ESC] to close", True, ACCENT_GOLD)
    surface.blit(sub, sub.get_rect(center=(box.centerx, box.y + 66)))

    pygame.draw.rect(surface, ACCENT_ORANGE, (box.centerx - 170, box.y + 92, 16, 16), border_radius=4)
    surface.blit(font_sub.render("Traditional Mode", True, TEXT_WHITE), (box.centerx - 146, box.y + 90))
    pygame.draw.rect(surface, ACCENT_GREEN, (box.centerx + 30, box.y + 92, 16, 16), border_radius=4)
    surface.blit(font_sub.render("AI Smart Mode", True, TEXT_WHITE), (box.centerx + 54, box.y + 90))

    metrics = [
        ("Happy Customers", trad_res["served"], ai_res["served"], "Higher = Better", ""),
        ("Lost Sales (Angry)", trad_res["angry"], ai_res["angry"], "Lower = Better", ""),
        ("Avg Wait Time", round(trad_res["avg_wait"], 1), round(ai_res["avg_wait"], 1), "Lower = Better", "s"),
    ]

    chart_bottom = box.bottom - 85
    max_bar_h = 240
    col_centers = [box.x + 145, box.centerx, box.right - 145]

    pygame.draw.line(surface, TEXT_MUTED, (box.x + 55, chart_bottom), (box.right - 55, chart_bottom), 2)

    for i, (m_name, v_trad, v_ai, hint, unit) in enumerate(metrics):
        cx = col_centers[i]
        top_val = max(v_trad, v_ai, 1)
        h_trad = int((v_trad / top_val) * max_bar_h)
        h_ai = int((v_ai / top_val) * max_bar_h)

        r_trad = pygame.Rect(cx - 52, chart_bottom - h_trad, 44, max(6, h_trad))
        pygame.draw.rect(surface, ACCENT_ORANGE, r_trad, border_top_left_radius=6, border_top_right_radius=6)
        lbl_t = font_sub.render(f"{v_trad}{unit}", True, ACCENT_ORANGE)
        surface.blit(lbl_t, lbl_t.get_rect(center=(r_trad.centerx, r_trad.top - 14)))

        r_ai = pygame.Rect(cx + 8, chart_bottom - h_ai, 44, max(6, h_ai))
        pygame.draw.rect(surface, ACCENT_GREEN, r_ai, border_top_left_radius=6, border_top_right_radius=6)
        lbl_a = font_sub.render(f"{v_ai}{unit}", True, ACCENT_GREEN)
        surface.blit(lbl_a, lbl_a.get_rect(center=(r_ai.centerx, r_ai.top - 14)))

        m_lbl = font_sub.render(m_name, True, TEXT_WHITE)
        h_lbl = font_small.render(hint, True, TEXT_MUTED)
        surface.blit(m_lbl, m_lbl.get_rect(center=(cx, chart_bottom + 22)))
        surface.blit(h_lbl, h_lbl.get_rect(center=(cx, chart_bottom + 42)))


def draw_dashboard(surface, ai_mode, stats, cashiers, logs, show_heatmap, bench_state):
    panel_rect = pygame.Rect(MALL_WIDTH, 0, WIDTH - MALL_WIDTH, HEIGHT)
    pygame.draw.rect(surface, BG_PANEL, panel_rect)

    x0 = MALL_WIDTH + 18
    w_box = WIDTH - MALL_WIDTH - 36

    surface.blit(font_title.render("MALL AI CONTROLLER", True, TEXT_WHITE), (x0, 16))

    mode_col = ACCENT_GREEN if ai_mode else ACCENT_ORANGE
    pygame.draw.rect(surface, CARD_BG, (x0, 52, w_box, 64), border_radius=10)
    pygame.draw.rect(surface, mode_col, (x0, 52, w_box, 64), 2, border_radius=10)
    if bench_state["active"]:
        mode_text = f"BENCHMARK: PHASE {bench_state['phase']}/2"
        desc = f"Testing {'AI' if ai_mode else 'TRADITIONAL'} ({bench_state['timer']:.1f}s)"
    else:
        mode_text = "MODE: AI SMART (A* + HEURISTIC)" if ai_mode else "MODE: TRADITIONAL (BLIND)"
        desc = "Crowd-Aware A* + Fault Recovery" if ai_mode else "Shortest Headcount Only"
    surface.blit(font_sub.render(mode_text, True, mode_col), (x0 + 12, 62))
    surface.blit(font_body.render(desc, True, TEXT_MUTED), (x0 + 12, 88))

    pygame.draw.rect(surface, CARD_BG, (x0, 128, w_box, 122), border_radius=10)
    avg_wait = (stats["total_wait"] / stats["served"]) if stats["served"] > 0 else 0.0
    kpis = [
        ("Happy Customers:", str(stats["served"]), ACCENT_GREEN),
        ("Angry / Lost Sales:", str(stats["angry"]), ACCENT_RED),
        ("Avg Wait Time:", f"{avg_wait:.1f} sec", ACCENT_BLUE),
        ("Crowd Heatmap:", "ON" if show_heatmap else "OFF", ACCENT_GOLD),
    ]
    for i, (k, v, col) in enumerate(kpis):
        yy = 138 + i * 27
        surface.blit(font_body.render(k, True, TEXT_MUTED), (x0 + 12, yy))
        val_lbl = font_sub.render(v, True, col)
        surface.blit(val_lbl, (x0 + w_box - val_lbl.get_width() - 12, yy - 2))

    pygame.draw.rect(surface, CARD_BG, (x0, 262, w_box, 88), border_radius=10)
    surface.blit(font_small.render("SHOPPER TYPES (Number = Items)", True, TEXT_WHITE), (x0 + 12, 270))
    legend = [
        (ACCENT_GOLD, "Flash (1-2 items, low patience)"),
        (ACCENT_BLUE, "Normal (3-5 items, avg patience)"),
        (ACCENT_PURPLE, "Bulk Cart (7-10 items, clogs line)"),
    ]
    for i, (col, txt) in enumerate(legend):
        yy = 292 + i * 18
        pygame.draw.circle(surface, col, (x0 + 18, yy + 6), 5)
        surface.blit(font_small.render(txt, True, TEXT_MUTED), (x0 + 30, yy))

    pygame.draw.rect(surface, CARD_BG, (x0, 362, w_box, 152), border_radius=10)
    surface.blit(font_small.render("LIVE AI BRAIN LOG", True, ACCENT_BLUE), (x0 + 12, 370))
    for i, entry in enumerate(logs[:6]):
        col = ACCENT_RED if ("[LOST]" in entry or "[FAULT]" in entry) else (ACCENT_GOLD if "[AI" in entry else TEXT_MUTED)
        surface.blit(font_small.render(entry[:44], True, col), (x0 + 12, 392 + i * 19))

    pygame.draw.rect(surface, CARD_BG, (x0, 526, w_box, 140), border_radius=10)
    controls = [
        "[SPACE] Switch AI / Traditional",
        "[F] Trigger FLASH SALE (+14)",
        "[H] Toggle Crowd Heatmap",
        "[B] Run Benchmark & Save Chart",
        "[Click Cashier] Break / Fix Lane",
    ]
    for i, c_txt in enumerate(controls):
        surface.blit(font_small.render(c_txt, True, TEXT_WHITE), (x0 + 12, 536 + i * 24))


def main():
    def reset_sim(seed=None):
        if seed is not None:
            random.seed(seed)
        cashiers = [
            Cashier(0, 130, 612, is_express=False),
            Cashier(1, 300, 612, is_express=False),
            Cashier(2, 470, 612, is_express=False),
            Cashier(3, 650, 612, is_express=True),
        ]
        shoppers = [Shopper() for _ in range(6)]
        stats = {"served": 0, "angry": 0, "total_wait": 0.0}
        logs = ["Ready! Press [B] for Benchmark or [SPACE] for AI."]
        return cashiers, shoppers, stats, logs

    ai_mode = False
    show_heatmap = False
    cashiers, shoppers, stats, logs = reset_sim()
    spawn_timer = 0.0
    crowd_grid = compute_crowd_grid(shoppers)

    bench = {
        "active": False,
        "phase": 1,
        "timer": 0.0,
        "flash_done": False,
        "fault_done": False,
        "trad_res": None,
        "ai_res": None,
        "show_chart": False,
        "saved": False,
    }

    running = True
    while running:
        raw_dt = clock.tick(FPS) / 1000.0
        dt = raw_dt * (2.2 if bench["active"] else 1.0)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not bench["active"] and not bench["show_chart"]:
                mx, my = event.pos
                for c in cashiers:
                    if c.rect.collidepoint(mx, my):
                        handle_cashier_breakdown(c, cashiers, ai_mode, logs, crowd_grid)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE and bench["show_chart"]:
                    bench["show_chart"] = False
                elif event.key == pygame.K_r:
                    bench["active"] = False
                    bench["show_chart"] = False
                    cashiers, shoppers, stats, logs = reset_sim()
                elif event.key == pygame.K_h:
                    show_heatmap = not show_heatmap
                elif event.key == pygame.K_b and not bench["active"]:
                    bench.update({
                        "active": True, "phase": 1, "timer": 0.0,
                        "flash_done": False, "fault_done": False,
                        "show_chart": False, "saved": False
                    })
                    ai_mode = False
                    cashiers, shoppers, stats, logs = reset_sim(seed=42)
                    logs.insert(0, "[BENCHMARK] Phase 1: Traditional (Seed 42)")
                elif not bench["active"] and not bench["show_chart"]:
                    if event.key == pygame.K_SPACE:
                        ai_mode = not ai_mode
                        if not ai_mode:
                            healthy_regs = [c for c in cashiers[:3] if not c.is_broken] or [cashiers[0]]
                            for s in cashiers[3].queue:
                                healthy_regs[0].queue.append(s)
                                s.assigned_cashier = healthy_regs[0]
                            cashiers[3].queue.clear()
                            cashiers[3].is_open = False
                        logs.insert(0, f"Switched to {'AI SMART' if ai_mode else 'TRADITIONAL'} mode.")
                    elif event.key == pygame.K_f:
                        for _ in range(14):
                            shoppers.append(Shopper())
                        logs.insert(0, "!!! FLASH SALE WAVE (+14 Shoppers) !!!")

        if bench["active"]:
            bench["timer"] += dt
            if bench["timer"] >= 2.5 and not bench["flash_done"]:
                bench["flash_done"] = True
                for _ in range(14):
                    shoppers.append(Shopper())
                logs.insert(0, "[BENCHMARK] Flash Sale triggered!")
            if bench["timer"] >= 6.5 and not bench["fault_done"]:
                bench["fault_done"] = True
                handle_cashier_breakdown(cashiers[1], cashiers, ai_mode, logs, crowd_grid)

            if bench["timer"] >= 14.0:
                avg_w = (stats["total_wait"] / stats["served"]) if stats["served"] > 0 else 0.0
                res = {"served": stats["served"], "angry": stats["angry"], "avg_wait": avg_w}
                if bench["phase"] == 1:
                    bench["trad_res"] = res
                    bench["phase"] = 2
                    bench["timer"] = 0.0
                    bench["flash_done"] = False
                    bench["fault_done"] = False
                    ai_mode = True
                    cashiers, shoppers, stats, logs = reset_sim(seed=42)
                    logs.insert(0, "[BENCHMARK] Phase 2: AI Smart (Seed 42)")
                else:
                    bench["ai_res"] = res
                    bench["active"] = False
                    bench["show_chart"] = True
                    logs.insert(0, "[BENCHMARK] Complete! Chart generated.")

        if not bench["show_chart"]:
            spawn_timer += dt
            if spawn_timer >= 1.5:
                spawn_timer = 0.0
                shoppers.append(Shopper())

            if ai_mode:
                total_waiting = sum(len(c.queue) for c in cashiers[:3] if not c.is_broken)
                if total_waiting >= 6 and not cashiers[3].is_open:
                    cashiers[3].is_open = True
                    logs.insert(0, "[AI ACTION] High load -> Opened Express!")
                elif total_waiting <= 2 and cashiers[3].is_open and len(cashiers[3].queue) == 0:
                    cashiers[3].is_open = False
                    logs.insert(0, "[AI ACTION] Low load -> Closed Express.")

            crowd_grid = compute_crowd_grid(shoppers)

            for c in cashiers:
                c.update(dt, stats)

            for s in shoppers[:]:
                s.update(dt, cashiers, ai_mode, stats, logs, crowd_grid)
                if s.y > HEIGHT + 20:
                    shoppers.remove(s)

        draw_mall_environment(screen, show_heatmap, crowd_grid)
        for c in cashiers:
            c.draw(screen)
        for s in shoppers:
            s.draw(screen, ai_mode)
        draw_dashboard(screen, ai_mode, stats, cashiers, logs, show_heatmap, bench)

        if bench["show_chart"]:
            draw_benchmark_overlay(screen, bench["trad_res"], bench["ai_res"])
            if not bench.get("saved"):
                pygame.image.save(screen.subsurface((0, 0, MALL_WIDTH, HEIGHT)), "benchmark_chart.png")
                bench["saved"] = True

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()