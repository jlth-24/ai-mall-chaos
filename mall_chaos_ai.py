import pygame
import random
import math
import sys

# --- إعدادات الشاشة والألوان ---
WIDTH, HEIGHT = 1120, 680
MALL_WIDTH = 780
FPS = 60

# لوحة ألوان عصرية (Dark Modern UI + ألوان مبهجة للمول)
BG_MALL = (241, 245, 249)       # أرضية المول الفاتحة
BG_PANEL = (15, 23, 42)         # خلفية لوحة التحكم الجانبية
CARD_BG = (30, 41, 59)
TEXT_WHITE = (248, 250, 252)
TEXT_MUTED = (148, 163, 184)
TEXT_DARK = (30, 41, 59)

ACCENT_BLUE = (56, 189, 248)    # زبون عادي
ACCENT_GOLD = (250, 204, 21)    # زبون مستعجل (Express)
ACCENT_PURPLE = (192, 132, 252) # زبون عربية مليانة (Bulk)
ACCENT_GREEN = (34, 197, 94)
ACCENT_RED = (239, 68, 68)
ACCENT_ORANGE = (249, 115, 22)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("CS313 AI Project: Black Friday Mall Chaos Simulator")
clock = pygame.time.Clock()

font_title = pygame.font.SysFont("segoeui", 22, bold=True)
font_sub = pygame.font.SysFont("segoeui", 16, bold=True)
font_body = pygame.font.SysFont("segoeui", 14)
font_small = pygame.font.SysFont("segoeui", 12, bold=True)


class Cashier:
    def __init__(self, idx, x, y, is_express=False):
        self.idx = idx
        self.x = x
        self.y = y
        self.is_express = is_express
        self.is_open = not is_express  # الكاشير السريع مقفول في البداية
        self.queue = []
        self.scan_timer = 0.0
        self.scan_speed = 0.45  # ثانية لكل قطعة

    def estimated_wait_time(self):
        """معادلة الـ AI لحساب الوقت المتوقع بالثواني في الطابور ده"""
        total_items = sum(s.items for s in self.queue)
        greeting_overhead = len(self.queue) * 1.2
        return (total_items * self.scan_speed) + greeting_overhead

    def update(self, dt, stats):
        if not self.is_open or not self.queue:
            self.scan_timer = 0.0
            return

        front_shopper = self.queue[0]
        # التأكد إن أول زبون وصل فعلياً قدام الكاشير
        dist = math.hypot(front_shopper.x - self.x, front_shopper.y - (self.y - 50))
        if dist < 12:
            self.scan_timer += dt
            if self.scan_timer >= self.scan_speed:
                self.scan_timer = 0.0
                front_shopper.items -= 1
                if front_shopper.items <= 0:
                    # خلص حسابه وماشي مبسوط
                    self.queue.pop(0)
                    front_shopper.state = "LEAVING_HAPPY"
                    stats["served"] += 1
                    stats["total_wait"] += front_shopper.wait_time

    def draw(self, surface):
        w, h = 110, 44
        rect = pygame.Rect(self.x - w // 2, self.y - h // 2, w, h)

        if not self.is_open:
            pygame.draw.rect(surface, (203, 213, 225), rect, border_radius=8)
            pygame.draw.rect(surface, (148, 163, 184), rect, 2, border_radius=8)
            lbl = font_small.render("CLOSED", True, (100, 116, 139))
            surface.blit(lbl, lbl.get_rect(center=rect.center))
            return

        color = ACCENT_GOLD if self.is_express else (15, 23, 42)
        txt_col = TEXT_DARK if self.is_express else TEXT_WHITE
        pygame.draw.rect(surface, color, rect, border_radius=8)

        title = f"EXPRESS <=3" if self.is_express else f"CASHIER #{self.idx + 1}"
        lbl = font_small.render(title, True, txt_col)
        surface.blit(lbl, lbl.get_rect(center=(self.x, self.y - 6)))

        wait_sec = self.estimated_wait_time()
        sub = font_small.render(f"Est: {wait_sec:.1f}s", True, txt_col)
        surface.blit(sub, sub.get_rect(center=(self.x, self.y + 10)))

        # شريط تقدم المسح الضوئي (Scan Progress)
        if self.queue and self.scan_timer > 0:
            prog = min(1.0, self.scan_timer / self.scan_speed)
            pygame.draw.rect(surface, ACCENT_GREEN, (rect.x + 8, rect.bottom + 4, int((w - 16) * prog), 5), border_radius=3)


class Shopper:
    def __init__(self, shopper_type=None):
        self.x = random.randint(80, MALL_WIDTH - 80)
        self.y = 45
        if shopper_type is None:
            shopper_type = random.choices(["NORMAL", "FLASH", "BULK"], weights=[0.5, 0.3, 0.2])[0]

        self.type = shopper_type
        if self.type == "FLASH":
            self.items = random.randint(1, 2)
            self.max_patience = 14.0  # صبره قليل جداً
            self.speed = 155
            self.color = ACCENT_GOLD
        elif self.type == "BULK":
            self.items = random.randint(7, 10)
            self.max_patience = 35.0  # صبره طويل بس بيعطل الطابور
            self.speed = 95
            self.color = ACCENT_PURPLE
        else:
            self.items = random.randint(3, 5)
            self.max_patience = 24.0
            self.speed = 125
            self.color = ACCENT_BLUE

        self.patience = self.max_patience
        self.state = "SHOPPING"
        self.shop_timer = random.uniform(1.5, 4.0)
        self.target_x = random.randint(100, MALL_WIDTH - 100)
        self.target_y = random.randint(110, 250)
        self.assigned_cashier = None
        self.wait_time = 0.0

    def move_towards(self, tx, ty, dt):
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        if dist > 2:
            step = min(dist, self.speed * dt)
            self.x += (dx / dist) * step
            self.y += (dy / dist) * step

    def update(self, dt, cashiers, ai_mode, stats, logs):
        if self.state == "SHOPPING":
            self.move_towards(self.target_x, self.target_y, dt)
            self.shop_timer -= dt
            if self.shop_timer <= 0:
                self.state = "QUEUING"
                self.assigned_cashier = self.pick_cashier(cashiers, ai_mode, logs)
                self.assigned_cashier.queue.append(self)

        elif self.state == "QUEUING":
            self.wait_time += dt
            self.patience -= dt

            # لو صبره خلص يرمي الحاجة ويمشي غضبان (خسارة مبيعات)
            if self.patience <= 0:
                if self in self.assigned_cashier.queue:
                    self.assigned_cashier.queue.remove(self)
                self.state = "LEAVING_ANGRY"
                stats["angry"] += 1
                logs.insert(0, f"[LOST] {self.type} shopper left angry!")
                return

            # حساب مكانه الفعلي في الطابور ورا الكاشير
            idx = self.assigned_cashier.queue.index(self)
            slot_x = self.assigned_cashier.x
            slot_y = self.assigned_cashier.y - 50 - (idx * 34)
            self.move_towards(slot_x, slot_y, dt)

        elif self.state in ("LEAVING_HAPPY", "LEAVING_ANGRY"):
            exit_x = MALL_WIDTH - 40 if self.state == "LEAVING_HAPPY" else 40
            self.move_towards(exit_x, HEIGHT + 30, dt)

    def pick_cashier(self, cashiers, ai_mode, logs):
        open_cashiers = [c for c in cashiers if c.is_open]

        if not ai_mode:
            # النظام العادي: يبص على عدد الناس فقط (Headcount) ويتجاهل عدد القطع!
            regulars = [c for c in open_cashiers if not c.is_express]
            chosen = min(regulars, key=lambda c: len(c.queue) + math.hypot(c.x - self.x, c.y - self.y) * 0.002)
            return chosen
        else:
            # نظام الـ AI الذكي: يحسب التكلفة الزمنية الحقيقية + يحترم قيود الـ Express
            valid_cashiers = []
            for c in open_cashiers:
                if c.is_express and self.items > 3:
                    continue  # قيد (Constraint): الكاشير السريع للقطع القليلة فقط
                valid_cashiers.append(c)

            def ai_heuristic(c):
                walk_time = math.hypot(c.x - self.x, c.y - self.y) / self.speed
                return c.estimated_wait_time() + walk_time

            chosen = min(valid_cashiers, key=ai_heuristic)
            if chosen.is_express:
                logs.insert(0, f"[AI ROUTE] Fast-tracked {self.items}-item shopper to Express!")
            return chosen

    def draw(self, surface, ai_mode):
        # رسم خط التوجيه الذكي في وضع الـ AI
        if ai_mode and self.state == "QUEUING" and self.assigned_cashier:
            pygame.draw.line(surface, (186, 230, 253), (int(self.x), int(self.y)),
                             (self.assigned_cashier.x, self.assigned_cashier.y - 25), 1)

        col = ACCENT_RED if self.state == "LEAVING_ANGRY" else self.color
        pygame.draw.circle(surface, col, (int(self.x), int(self.y)), 14)
        pygame.draw.circle(surface, TEXT_DARK, (int(self.x), int(self.y)), 14, 2)

        # رقم القطع جوه الدائرة
        item_lbl = font_small.render(str(self.items), True, TEXT_DARK if col != ACCENT_RED else TEXT_WHITE)
        surface.blit(item_lbl, item_lbl.get_rect(center=(int(self.x), int(self.y))))

        # شريط الصبر (Mood / Patience Bar) فوق الزبون أثناء الانتظار
        if self.state == "QUEUING":
            ratio = max(0.0, self.patience / self.max_patience)
            bar_col = ACCENT_GREEN if ratio > 0.5 else (ACCENT_GOLD if ratio > 0.25 else ACCENT_RED)
            pygame.draw.rect(surface, (203, 213, 225), (self.x - 14, self.y - 22, 28, 4))
            pygame.draw.rect(surface, bar_col, (self.x - 14, self.y - 22, int(28 * ratio), 4))


def draw_mall_environment(surface):
    surface.fill(BG_MALL)

    # رسم الرفوف الملونة في الجزء العلوي للمول
    shelf_colors = [(99, 102, 241), (20, 184, 166), (244, 63, 94), (245, 158, 11)]
    for i in range(4):
        sx = 85 + i * 175
        sy = 95
        pygame.draw.rect(surface, shelf_colors[i], (sx, sy, 115, 36), border_radius=8)
        lbl = font_small.render(f"AISLE {i + 1}", True, TEXT_WHITE)
        surface.blit(lbl, lbl.get_rect(center=(sx + 57, sy + 18)))

    # خط فاصل لمنطقة الكاشيرات
    pygame.draw.line(surface, (203, 213, 225), (30, 560), (MALL_WIDTH - 30, 560), 2)
    zone_lbl = font_small.render("CHECKOUT ZONE", True, (148, 163, 184))
    surface.blit(zone_lbl, (35, 566))


def draw_dashboard(surface, ai_mode, stats, cashiers, logs):
    panel_rect = pygame.Rect(MALL_WIDTH, 0, WIDTH - MALL_WIDTH, HEIGHT)
    pygame.draw.rect(surface, BG_PANEL, panel_rect)

    x0 = MALL_WIDTH + 20
    w_box = WIDTH - MALL_WIDTH - 40

    # العنوان
    surface.blit(font_title.render("MALL AI CONTROLLER", True, TEXT_WHITE), (x0, 20))

    # بطاقة الوضع الحالي (Traditional vs AI)
    mode_col = ACCENT_GREEN if ai_mode else ACCENT_ORANGE
    pygame.draw.rect(surface, CARD_BG, (x0, 60, w_box, 68), border_radius=10)
    pygame.draw.rect(surface, mode_col, (x0, 60, w_box, 68), 2, border_radius=10)
    mode_text = "MODE: AI SMART ROUTING" if ai_mode else "MODE: TRADITIONAL (BLIND)"
    surface.blit(font_sub.render(mode_text, True, mode_col), (x0 + 14, 72))
    desc = "Heuristic Wait + Dynamic Express" if ai_mode else "Shortest Headcount Only"
    surface.blit(font_body.render(desc, True, TEXT_MUTED), (x0 + 14, 98))

    # الإحصائيات (KPIs)
    pygame.draw.rect(surface, CARD_BG, (x0, 142, w_box, 125), border_radius=10)
    avg_wait = (stats["total_wait"] / stats["served"]) if stats["served"] > 0 else 0.0
    kpis = [
        ("Happy Customers:", str(stats["served"]), ACCENT_GREEN),
        ("Angry / Lost Sales:", str(stats["angry"]), ACCENT_RED),
        ("Avg Wait Time:", f"{avg_wait:.1f} sec", ACCENT_BLUE),
        ("Express Lane:", "ACTIVE" if cashiers[3].is_open else "CLOSED", ACCENT_GOLD),
    ]
    for i, (k, v, col) in enumerate(kpis):
        yy = 154 + i * 27
        surface.blit(font_body.render(k, True, TEXT_MUTED), (x0 + 14, yy))
        val_lbl = font_sub.render(v, True, col)
        surface.blit(val_lbl, (x0 + w_box - val_lbl.get_width() - 14, yy - 2))

    # دليل ألوان الزباين
    pygame.draw.rect(surface, CARD_BG, (x0, 280, w_box, 95), border_radius=10)
    surface.blit(font_small.render("SHOPPER TYPES (Number = Items)", True, TEXT_WHITE), (x0 + 14, 290))
    legend = [
        (ACCENT_GOLD, "Flash (1-2 items, low patience)"),
        (ACCENT_BLUE, "Normal (3-5 items, avg patience)"),
        (ACCENT_PURPLE, "Bulk Cart (7-10 items, clogs line)"),
    ]
    for i, (col, txt) in enumerate(legend):
        yy = 315 + i * 19
        pygame.draw.circle(surface, col, (x0 + 20, yy + 6), 6)
        surface.blit(font_small.render(txt, True, TEXT_MUTED), (x0 + 34, yy))

    # سجل قرارات الـ AI الحية (Live AI Decision Log)
    pygame.draw.rect(surface, CARD_BG, (x0, 388, w_box, 165), border_radius=10)
    surface.blit(font_small.render("LIVE AI BRAIN LOG", True, ACCENT_BLUE), (x0 + 14, 398))
    for i, entry in enumerate(logs[:6]):
        col = ACCENT_RED if "[LOST]" in entry else (ACCENT_GOLD if "[AI" in entry else TEXT_MUTED)
        surface.blit(font_small.render(entry[:42], True, col), (x0 + 14, 422 + i * 20))

    # أزرار التحكم للعرض الحي
    pygame.draw.rect(surface, CARD_BG, (x0, 566, w_box, 94), border_radius=10)
    controls = [
        "[SPACE] Switch AI / Traditional",
        "[F] Trigger FLASH SALE! (+14 shoppers)",
        "[R] Reset Simulation",
    ]
    for i, c_txt in enumerate(controls):
        surface.blit(font_small.render(c_txt, True, TEXT_WHITE), (x0 + 14, 578 + i * 25))


def main():
    def reset_sim():
        cashiers = [
            Cashier(0, 130, 610, is_express=False),
            Cashier(1, 300, 610, is_express=False),
            Cashier(2, 470, 610, is_express=False),
            Cashier(3, 650, 610, is_express=True),
        ]
        shoppers = [Shopper() for _ in range(6)]
        stats = {"served": 0, "angry": 0, "total_wait": 0.0}
        logs = ["System initialized. Press SPACE for AI."]
        return cashiers, shoppers, stats, logs

    ai_mode = False
    cashiers, shoppers, stats, logs = reset_sim()
    spawn_timer = 0.0

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    ai_mode = not ai_mode
                    if not ai_mode:
                        # إغلاق الكاشير السريع وإرجاع زباينه في الوضع العادي
                        for s in cashiers[3].queue:
                            cashiers[0].queue.append(s)
                            s.assigned_cashier = cashiers[0]
                        cashiers[3].queue.clear()
                        cashiers[3].is_open = False
                    logs.insert(0, f"Switched to {'AI SMART' if ai_mode else 'TRADITIONAL'} mode.")
                elif event.key == pygame.K_f:
                    # قنبلة التخفيضات (Flash Sale)
                    for _ in range(14):
                        shoppers.append(Shopper())
                    logs.insert(0, "!!! FLASH SALE WAVE (+14 Shoppers) !!!")
                elif event.key == pygame.K_r:
                    cashiers, shoppers, stats, logs = reset_sim()

        # توليد زباين جدد بشكل مستمر
        spawn_timer += dt
        if spawn_timer >= 1.6:
            spawn_timer = 0.0
            shoppers.append(Shopper())

        # منطق فتح/قفل الكاشير السريع ديناميكياً في وضع الـ AI (Dynamic Resource Allocation)
        if ai_mode:
            total_waiting = sum(len(c.queue) for c in cashiers[:3])
            if total_waiting >= 6 and not cashiers[3].is_open:
                cashiers[3].is_open = True
                logs.insert(0, "[AI ACTION] High load -> Opened Express!")
            elif total_waiting <= 2 and cashiers[3].is_open and len(cashiers[3].queue) == 0:
                cashiers[3].is_open = False
                logs.insert(0, "[AI ACTION] Low load -> Closed Express.")

        # تحديث الكاشيرات والزباين
        for c in cashiers:
            c.update(dt, stats)

        for s in shoppers[:]:
            s.update(dt, cashiers, ai_mode, stats, logs)
            if s.y > HEIGHT + 20:
                shoppers.remove(s)

        # الرسم
        draw_mall_environment(screen)
        for c in cashiers:
            c.draw(screen)
        for s in shoppers:
            s.draw(screen, ai_mode)
        draw_dashboard(screen, ai_mode, stats, cashiers, logs)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()