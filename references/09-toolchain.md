# 09 工具链：HTML→PPTX / PNG / Excel 硬约束与踩坑

仅在需要生成可编辑 PPTX、高清物料图、Excel 台账时读取本文件。

## 推荐链路

```
数据脚本(data.py / plan52.py)
  → 生成 slides/*.html + deck.css
  → html2pptx → 可编辑 PPTX
  → Playwright 截图 → 高清 PNG
  → openpyxl → XLSX 台账
  → 逐页 ViewImage / 导出图质检
```

技能选型参考：优先选带「HTML→可编辑 PPTX + 设计体检」链路的方案；对比时看是否有逐页校验、字体回退处理、自定义画布支持。

## HTML → PPTX 硬约束

1. **画布**：标准页 960×540pt；竖版 930×1315pt；横版/日历 1200×800pt。`body` 的 width/height 用 pt，与 PPT layout 英寸换算：1200pt = 16.6667in，800pt = 11.1111in。
2. **自定义画布**：导出脚本写死 `pres.layout='LAYOUT_WIDE'` 时，新建导出脚本先 `pres.defineLayout({name,width,height})` 再 `pres.layout=name`；html2pptx 校验用的是 `pres.presLayout`，误差 >0.1in 会报错。
3. **细线**：`border-bottom` 在转换中会丢失；改用 `height:1pt;background:#7C847E` 实色块。0.75pt + 浅灰在 PPTX 里几乎不可见。
4. **页脚余量**：底部至少留 0.5 英寸（36pt）；中文字体回退会撑高行高，注释与表格末行再留 ≥20pt。内容纵向超出 1.5pt 也会失败。
5. **深色封面**：必须给 `body` 加 `dark` class，否则浅字打在浅底上全白；缩略图看不出来，必须逐页看大图。
6. **竖排居中**：`line-height` 垂直居中在 PPTX 里会掉到框底；改 `line-height:1` + 手工 top 偏移（如 57pt 框内 19.5pt 字，top 加 16.3pt）。
7. **中文路径**：`pptxgenjs` 读图时会把路径 URL-encode 但不 decode，含中文目录会 ENOENT。导出前把 slides + assets 复制到 `/tmp/xxxbuild` 等纯 ASCII 路径。
8. **文件名补零**：一律 `%02d`；`"%d" % (8+q+1)` 在 q≥1 时会生成 `010-`，字典序插到 `02-` 前面。
9. **绝对定位**：模块 top 必须按内容高度留足，否则下方模块被压住；固定行距遇到两行文案会串行，把条目宽度放大到单行。

## Playwright 截图

- 竖版展板：`viewport 1240×1754` + `deviceScaleFactor: 3` → 3720×5262（A3@318dpi）
- 横版/日历：body 1200×800pt = 1600×1067px，`viewport 1600×1067` + DSF 3 → 4800×3201
- 用 `file://` + `waitUntil:'networkidle'`，截图前 `waitForTimeout(120)`
- 参数路径用 `path.resolve(process.argv[2/3])`，避免相对路径解析错误

## 数据脚本

- 单一数据源：`plan52.py::weeks()` 或 `data.py` 同时驱动 PPT、Excel、展板、日历
- Excel：openpyxl，冻结首行、自动筛选、状态列下拉验证、打印区域、月度统计公式
- 农历/节假日：`lunardate`（或等价库）反查，不硬编码记忆值；法定假期另按当年国务院通知配置
- 图片：PIL 裁切/拼 contact sheet 做批量质检

## 微信取证

`mp.weixin.qq.com` 必须带完整 `&chksm=` 参数并用 headless Chrome 打开，直连一律返回验证页；图片域名 `mmbiz.qpic.cn` 可直接下载，无需 referer。

## 质检流程

1. 生成 contact sheet（12 页缩略图）看整体
2. 逐页大图检查文字碰撞、溢出、浅字浅底
3. PPTX 用 `python-pptx` 读页数与尺寸；XLSX 用 `openpyxl` 读表数
4. 必要时 soffice → pdf → pdftoppm 复核 PPTX 实际渲染
5. 归档前后做文件清单 diff 与体积比对
