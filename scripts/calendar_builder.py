#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对外活动日历生成器（项目无关版）。

用法：
    python3 calendar_builder.py calendar_config.json ./out_html

输入 JSON 结构见 calendar_config.example.json。
输出 12 个 HTML，画布 1200×800pt，周一开头，7 列 × 5–6 行。
生成后可用 Playwright 截 PNG、用 html2pptx 导可编辑 PPTX（见 references/09-toolchain.md）。

设计原则：每一天都必须有「访客可参与」的对外主题；内部运营动作不得进入日历。
优先级：法定假日逐日 > 寒暑假档 > 节点日 > 周末主活动 > 工作日固定栏目。
"""
import os, sys, json, calendar
from datetime import date, timedelta

W, H, M = 1200, 800, 40
CN = ["", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"]
DEFAULT_SEASON = {"12": "#2F4A5A", "1": "#2F4A5A", "2": "#2F4A5A",
                  "3": "#5B6E45", "4": "#5B6E45", "5": "#5B6E45",
                  "6": "#8A6A3F", "7": "#8A6A3F", "8": "#8A6A3F",
                  "9": "#A9613C", "10": "#A9613C", "11": "#A9613C"}
LV = {"常": "#7E9B78", "季": "#C29A57", "爆": "#A9613C"}
LVN = {"常": "常设栏目", "季": "季节主题", "爆": "全年爆点"}
TINT = {"常": "#EFF2EA", "季": "#F8F0E2", "爆": "#F7E5DA"}
KIND = {"holiday": ("#2F5F70", "#DDE9ED"),
        "winter": ("#7E97A6", "#EEF3F5"),
        "summer": ("#B08A55", "#F7F0E2"),
        "node": ("#A9613C", "#F7E5DA"),
        "weekend": ("#7E9B78", None),
        "daily": ("#C9CCC2", None)}
SERIF = '"Songti SC","Source Han Serif SC",serif'
MONO = '"SF Mono","Menlo",monospace'


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def P(left, top, width, txt, fs, color="#16211D", lh=1.4, align="left",
      weight="400", fam='"PingFang SC","Helvetica Neue",sans-serif', ls=None):
    st = "font-size:%.1fpt;line-height:%.2f;color:%s;text-align:%s;font-weight:%s;font-family:%s;" % (
        fs, lh, color, align, weight, fam)
    if ls:
        st += "letter-spacing:%.2fpt;" % ls
    return '<div style="position:absolute;left:%.1fpt;top:%.1fpt;width:%.1fpt;"><p style="%s">%s</p></div>' % (
        left, top, width, st, txt)


def BOX(left, top, w, h, bg=None):
    st = "position:absolute;left:%.1fpt;top:%.1fpt;width:%.1fpt;height:%.1fpt;" % (left, top, w, h)
    if bg:
        st += "background:%s;" % bg
    return '<div style="%s"></div>' % st


def d(s):
    return date.fromisoformat(s)


class Builder:
    def __init__(self, cfg):
        self.cfg = cfg
        self.Y = int(cfg["year"])
        self.periods = [(p[0], d(p[1]), d(p[2]), p[3] if len(p) > 3 else "holiday")
                        for p in cfg.get("holiday_periods", [])]
        self.makeup = {d(x) for x in cfg.get("makeup_workdays", [])}
        self.holi = {d(k): v for k, v in cfg.get("holiday_days", {}).items()}
        self.vac = {d(k): v for k, v in cfg.get("vacation_days", {}).items()}
        self.node = {d(k): v for k, v in cfg.get("node_days", {}).items()}
        self.weekend = {d(k): v for k, v in cfg.get("weekend_days", {}).items()}
        self.col = cfg.get("weekday_columns", {})
        self.items = cfg.get("month_items", {})
        self.terms = {d(k): v for k, v in cfg.get("terms", {}).items()}
        self.fest = {d(k): v for k, v in cfg.get("fest", {}).items()}
        self.tag = cfg.get("month_tag", {})
        self.line = cfg.get("month_line", {})
        self.season = dict(DEFAULT_SEASON)
        self.season.update(cfg.get("season_color", {}))
        self.title = cfg.get("title", "%d 活动日历" % self.Y)

    def period_kind(self, dd):
        for name, a, b, kind in self.periods:
            if a <= dd <= b and kind in ("winter", "summer"):
                return kind
        return None

    def week_word(self, dd):
        sat = dd + timedelta(days=(5 - dd.weekday()))
        for k in range(0, 3):
            s = sat - timedelta(days=7 * k)
            if s in self.weekend:
                return self.weekend[s][1].split("·")[0].strip()[:9]
        return "街区日常"

    def info(self, dd):
        if dd in self.holi:
            tag, title, venue, tm = self.holi[dd]
            return dict(kind="holiday", tag=tag, title=title,
                        sub="%s · %s" % (venue, tm), foot="法定假日")
        if dd in self.vac:
            tag, title, venue, tm = self.vac[dd]
            k = self.period_kind(dd) or "winter"
            return dict(kind=k, tag=tag, title=title,
                        sub="%s · %s" % (venue, tm), foot="寒假档" if k == "winter" else "暑期档")
        if dd in self.node:
            tag, title, venue, tm = self.node[dd]
            return dict(kind="node", tag=tag, title=title,
                        sub="%s · %s" % (venue, tm), foot="节点活动")
        if dd in self.weekend:
            tag, title, venue, tm, lv = self.weekend[dd]
            return dict(kind="weekend", tag=tag or self.fest.get(dd, ""), title=title,
                        sub="%s · %s" % (venue, tm), foot=LVN.get(lv, "周末主题"), lv=lv)
        if dd.weekday() >= 5:
            return dict(kind="weekend", tag=self.fest.get(dd, ""), title="街区周末 · 主题市集",
                        sub="全街 · 全天", foot="周末主题", lv="常")
        col = self.col.get(str(dd.weekday()), ["街区日常", "全街", "全天"])
        words = self.items.get(str(dd.month), ["当季选物"] * 5)
        idx = min((dd.day - 1) // 7, len(words) - 1)
        return dict(kind="daily", tag=self.terms.get(dd, "") or self.fest.get(dd, ""),
                    title="%s · %s" % (col[0], words[idx]),
                    sub="%s · %s" % (col[1], col[2]),
                    foot="本周 · " + self.week_word(dd))

    def chips(self, m):
        out, seen = [], set()
        for name, a, b, kind in self.periods:
            if a.month != m and b.month != m:
                continue
            if a.month == m and b.month == m:
                s = "%s %d–%d" % (name, a.day, b.day)
            elif a.month == m:
                s = "%s %d–%d/%d" % (name, a.day, b.month, b.day)
            else:
                s = "%s %d/%d–%d/%d" % (name, a.month, a.day, b.month, b.day)
            if name not in seen:
                out.append((s, kind in ("holiday",)))
                seen.add(name)
        for dd, nm in sorted(self.fest.items()):
            if dd.month == m and nm not in seen:
                out.append(("%s %d/%d" % (nm, dd.month, dd.day), False))
                seen.add(nm)
        return out[:4]

    def build_month(self, m):
        first = date(self.Y, m, 1)
        ndays = calendar.monthrange(self.Y, m)[1]
        start = first - timedelta(days=first.weekday())
        end = date(self.Y, m, ndays)
        cells, dd = [], start
        while dd <= end:
            cells.append(dd)
            dd += timedelta(days=1)
        while len(cells) % 7:
            cells.append(dd)
            dd += timedelta(days=1)
        rows = len(cells) // 7
        sc = self.season.get(str(m), "#2F4A5A")
        h = []
        h.append(BOX(0, 0, W, 70, sc))
        h.append(P(M, 5, 120, "%02d" % m, 42, "#F4F6EE", 1.0, "left", "400", SERIF, -1.5))
        h.append(P(M + 68, 21, 160, CN[m] + "月", 22, "#F4F6EE", 1.0, "left", "400", SERIF))
        h.append(P(M + 72, 45, 380, self.title, 8.5, "#C9D6C9", 1.2, "left", "400", MONO, 1.0))
        h.append(P(W - M - 320, 24, 320, "%02d / 12　·　%s" % (m, self.tag.get(str(m), "")),
                   9, "#DCE4DA", 1.2, "right", "400", MONO, 1.2))
        h.append(P(W - M - 320, 42, 320, "VISITOR EVENT CALENDAR", 7, "#A8B8AA", 1.2,
                   "right", "400", MONO, 1.4))
        h.append(P(M, 80, 1120, self.line.get(str(m), ""), 11.5, "#2F3A34", 1.4))

        cy, x = 104, M + 52
        h.append(P(M, cy + 2, 46, "本月档期", 7.6, "#8C948A", 1.2, "left", "500"))
        for txt, strong in self.chips(m):
            wd = 11 + len(txt.replace(" ", "")) * 7.2
            h.append(BOX(x, cy - 1, wd, 17, "#E5E9DC" if not strong else "#D8E0CF"))
            h.append(P(x, cy + 2, wd, txt, 7.4, "#3E4A42" if not strong else "#2F5F48", 1.2,
                       "center", "500"))
            x += wd + 6

        wy = 132
        for i, nm in enumerate(["一", "二", "三", "四", "五", "六", "日"]):
            h.append(P(M + i * 160, wy, 160, nm, 9.5,
                       "#A9613C" if i >= 5 else "#6B736A", 1.2, "center", "600", None, 2.4))
        h.append(BOX(M, wy + 20, 1120, 0.75, "#C9CCC2"))

        gy, gh = 158, 690 - 158
        ch = gh / rows
        kc = {}
        for idx, dd in enumerate(cells):
            r_, c_ = divmod(idx, 7)
            x, y = M + c_ * 160, gy + r_ * ch
            inm = dd.month == m
            info = self.info(dd) if inm else None
            if inm:
                kc[info["kind"]] = kc.get(info["kind"], 0) + 1
            bg = "#F0F1EB" if not inm else (KIND[info["kind"]][1] or TINT.get(info.get("lv", "常")))
            if bg:
                h.append(BOX(x, y, 160, ch, bg))
            h.append(BOX(x, y, 160, 0.6, "#E2E5DA"))
            h.append(BOX(x, y, 0.6, ch, "#E2E5DA"))
            if inm:
                h.append(BOX(x, y, 3, ch, KIND[info["kind"]][0]))
            dn = "#16211D" if inm else "#B0B6AB"
            if dd.weekday() >= 5:
                dn = "#A9613C" if inm else "#C9B7AC"
            h.append(P(x + 7, y + 3, 40, str(dd.day), 14, dn, 1.0, "left", "600", MONO))
            if not inm:
                continue
            if dd in self.makeup:
                h.append(P(x + 27, y + 6, 24, "班", 6.6, "#9AA196", 1.0, "left", "500"))
            elif info["kind"] == "holiday":
                h.append(P(x + 27, y + 6, 24, "休", 6.6, "#5E7C86", 1.0, "left", "500"))
            tag = info["tag"]
            if tag:
                if info["kind"] in ("holiday", "node"):
                    tw = 7 + len(tag) * 6.6
                    h.append(BOX(x + 160 - tw - 5, y + 5, tw, 12, KIND[info["kind"]][0]))
                    h.append(P(x + 160 - tw - 5, y + 6.4, tw, tag, 6.8, "#FFFFFF", 1.0,
                               "center", "500"))
                else:
                    h.append(P(x + 160 - 71, y + 6, 66, tag, 7.0, "#A9613C", 1.2, "right"))
            h.append(P(x + 7, y + 20, 146, esc(info["title"]), 9.8, "#16211D", 1.24,
                       "left", "400", SERIF))
            h.append(P(x + 7, y + 49, 146, esc(info["sub"]), 6.8, "#77807A", 1.3))
            h.append(P(x + 7, y + ch - 14, 146, esc(info["foot"]), 6.1, "#9AA196", 1.2))

        fy = 700
        h.append(BOX(M, fy, 1120, 0.75, "#C9CCC2"))
        legend = [("日常栏目", KIND["daily"][0]), ("周末主题", KIND["weekend"][0]),
                  ("节点活动", KIND["node"][0]), ("法定假日", KIND["holiday"][0]),
                  ("寒暑假档", KIND["winter"][0])]
        for k, (a, c) in enumerate(legend):
            xx = M + k * 74
            h.append(BOX(xx, fy + 12, 7, 7, c))
            h.append(P(xx + 11, fy + 9, 60, a, 7.8, "#4A544C", 1.3))
        h.append(P(M + 380, fy + 9, 300, "每日开放 10:00–22:00　｜　活动免费 · 部分需预约",
                   7.8, "#8C948A", 1.3))
        h.append(P(W - M - 420, fy + 9, 420,
                   "周末主题 %d 天　·　假日与假期 %d 天　·　节庆节点 %d 天" % (
                       kc.get("weekend", 0),
                       kc.get("holiday", 0) + kc.get("winter", 0) + kc.get("summer", 0),
                       kc.get("node", 0)),
                   7.8, "#5F6862", 1.3, "right", "400", MONO, 0.2))
        return ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>'
                '*{margin:0;padding:0;box-sizing:border-box}'
                'body{width:%spt;height:%spt;background:#F6F7F2;overflow:hidden;'
                'position:relative;font-family:"PingFang SC",sans-serif}</style></head>'
                '<body>%s</body></html>' % (W, H, "".join(h)))

    def run(self, outdir):
        os.makedirs(outdir, exist_ok=True)
        for m in range(1, 13):
            with open(os.path.join(outdir, "c%02d.html" % m), "w", encoding="utf-8") as f:
                f.write(self.build_month(m))
        print("generated 12 HTML ->", outdir)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: calendar_builder.py <config.json> <out_dir>")
    with open(sys.argv[1], encoding="utf-8") as f:
        Builder(json.load(f)).run(sys.argv[2])
