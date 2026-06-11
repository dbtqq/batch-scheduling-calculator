# batch-scheduling-calculator

化工间歇过程 Flow Shop 调度计算器，使用 Python、Streamlit 和 Plotly 构建。

## 功能

- 输入工件数 `n`、设备数 `m` 和每个工件在每台设备上的加工时间。
- 默认处理 Flow Shop 问题，即所有工件都按 `M1 -> M2 -> ... -> Mm` 的顺序加工。
- 支持以下求解方式：
  - `n/2/F/Fmax`：Johnson 两机规则。
  - `n/3/F/Fmax`：满足条件时使用三机 Johnson 扩展规则。
  - 小规模 `n/m/F/Fmax`：当 `n <= 8` 时使用全排列枚举求严格最优解。
  - 手动输入任意工件排序，并计算对应时间表和 `Fmax`。
- 输出最优或推荐工件顺序、最短或对应 `Fmax`、开始/完成时间表和交互式甘特图。

## 安装与运行

进入项目目录：

```bash
cd D:\Lenovo\vibecoding\batch-scheduling-calculator
```

安装依赖：

```bash
pip install -r requirements.txt
```

启动网页应用：

```bash
streamlit run app.py
```

启动后，浏览器会打开 Streamlit 页面。也可以在终端输出中查看本地访问地址，通常是：

```text
http://localhost:8501
```

## 使用方法

打开页面后，默认显示 5 个工件、3 台设备的空白输入表格。填写加工时间后，点击“计算调度”即可查看排序、`Fmax`、时间表和甘特图。

侧边栏提供“载入默认示例数据”按钮，方便快速测试；也可以点击“清空输入”恢复空白表格。

## 免费网页部署

推荐使用 Streamlit Community Cloud 免费部署：

1. 将本项目上传到 GitHub 公开仓库。
2. 打开 Streamlit Community Cloud：https://share.streamlit.io/
3. 使用 GitHub 登录并授权。
4. 点击 `Create app` 或 `New app`。
5. 选择本项目仓库，入口文件填写：

```text
app.py
```

6. 点击部署，完成后会得到一个公开访问网址，可放入 PPT 或生成二维码。

## 说明

- `Fmax` 表示 Flow Shop 调度中的总完成时间，也就是最后一个工件在最后一台设备上的完成时间。
- 三机 Johnson 扩展规则仅在满足 `min(M1) >= max(M2)` 或 `min(M3) >= max(M2)` 时可保证最优。
- 全排列枚举会随工件数量快速变慢，因此程序限制为 `n <= 8`。
