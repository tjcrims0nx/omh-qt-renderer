import argparse
import json
import shutil
import sys
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QMainWindow, QScrollArea, QToolButton, QVBoxLayout, QWidget

HERE = Path(__file__).resolve().parent
MAX = 32768
PLAIN = Qt.TextFormat.PlainText

def label(style, value=""):
    widget = QLabel(value)
    widget.setObjectName(style)
    widget.setTextFormat(PLAIN)
    widget.setWordWrap(True)
    return widget

class Card(QFrame):
    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.setObjectName("card")
        self.layout = QVBoxLayout(self)
        if kind == "SourceExcerpt":
            self.title = QToolButton(text="Source")
            self.title.setCheckable(True)
            self.title.setArrowType(Qt.ArrowType.RightArrow)
            self.title.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.title.toggled.connect(self.reveal)
        else:
            self.title = label("finding")
        self.detail = label("detail")
        self.layout.addWidget(self.title)
        self.layout.addWidget(self.detail)
        self.detail.setVisible(kind != "SourceExcerpt")

    def reveal(self, active):
        self.title.setArrowType(Qt.ArrowType.DownArrow if active else Qt.ArrowType.RightArrow)
        self.detail.setVisible(active)

    def update_card(self, props):
        if self.kind == "SourceExcerpt":
            self.title.setText(str(props.get("location", "")))
            self.detail.setText(str(props.get("quote", "")))
        else:
            self.title.setText(str(props.get("title", "")))
            self.detail.setText(str(props.get("detail", "")))

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Harness · OpenUI Qt Renderer")
        self.resize(840, 660)
        self.cards = {}
        scroll = QScrollArea(widgetResizable=True)
        content = QWidget()
        self.flow = QVBoxLayout(content)
        self.flow.setContentsMargins(36, 32, 36, 32)
        self.flow.setSpacing(14)
        self.flow.addWidget(label("brand", "OPENMIND HARNESS  /  NATIVE QT RENDERER"))
        self.status = label("status", "Waiting for an OpenUI Lang stream…")
        self.flow.addWidget(self.status)
        self.title = label("title")
        self.summary = label("summary")
        self.flow.addWidget(self.title)
        self.flow.addWidget(self.summary)
        self.rows = QVBoxLayout()
        self.flow.addLayout(self.rows)
        self.flow.addStretch()
        scroll.setWidget(content)
        self.setCentralWidget(scroll)
        self.frames = 0
        self.engine = None
        self.parser = QProcess(self)
        self.parser.readyReadStandardOutput.connect(self.read_frames)
        self.parser.errorOccurred.connect(self.parser_error)
        self.parser.finished.connect(self.parser_exited)
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Install Node.js 20+ and run npm ci.")
        self.parser.start(node, [str(HERE / "parser.mjs")])
        self.completed = False
        self.failed = False

    def parser_error(self, _error):
        if not self.completed and not self.failed:
            self.status.setText("Could not run the OpenUI parser.")
            self.failed = True

    def closeEvent(self, event):
        for proc in (self.engine, self.parser):
            if proc and proc.state() != QProcess.ProcessState.NotRunning:
                proc.blockSignals(True)
                proc.kill()
                proc.waitForFinished(1000)
        super().closeEvent(event)

    def feed(self, chunk, done=False):
        if not self.failed:
            self.parser.write((json.dumps({"chunk":chunk,"done":done})+"\n").encode())
            if done:
                self.parser.closeWriteChannel()

    def parser_exited(self, code, _status):
        if code and not self.failed:
            self.status.setText("OpenUI parser stopped. Install dependencies or check the input.")
            self.failed = True

    def read_frames(self):
        while self.parser.canReadLine():
            frame = json.loads(bytes(self.parser.readLine()))
            self.frames += 1
            if "error" in frame:
                self.status.setText("OpenUI could not render this stream: "+frame["error"])
                self.failed = True
                continue
            root = frame["root"]
            if root:
                props = root["props"]
                self.title.setText(str(props.get("title", "")))
                self.summary.setText(str(props.get("summary", "")))
                active = []
                for field, expected in (("findings","Finding"), ("sources","SourceExcerpt")):
                    for index, item in enumerate((props.get(field) or [])[:30]):
                        if not item or item.get("typeName") != expected:
                            continue
                        key = expected + ":" + str(item.get("componentId") or index) + ":" + str(index)
                        card = self.cards.get(key)
                        if card is None:
                            card = self.cards[key] = Card(expected)
                        card.update_card(item["props"])
                        active.append(key)
                for key in list(self.cards):
                    if key not in active:
                        removed = self.cards.pop(key)
                        self.rows.removeWidget(removed)
                        removed.deleteLater()
                for index, key in enumerate(active):
                    card = self.cards[key]
                    if self.rows.indexOf(card) != index:
                        self.rows.removeWidget(card)
                        self.rows.insertWidget(index, card)
            self.completed = frame["done"]
            self.status.setText("Rendering complete" if self.completed else "Rendering as OpenUI arrives…")

STYLE = """
QMainWindow, QScrollArea, QWidget { background:#151023; color:#f4ecff; font-size:15px; }
QLabel#brand { color:#d3a3ff; font-size:13px; font-weight:700; }
QLabel#title { font-size:36px; font-weight:700; }
QLabel#status, QLabel#summary, QLabel#detail { color:#dacbea; }
QFrame#card { background:#251936; border:1px solid #604781; border-radius:10px; }
QFrame#card QLabel { background:transparent; }
QLabel#finding { color:#edd7ff; font-weight:700; }
QToolButton { color:#ddabff; font-weight:700; padding:5px; }
"""

def main():
    opts = argparse.ArgumentParser(description="Render streamed OpenUI Lang in native Qt Widgets.")
    opts.add_argument("program", nargs="?", default=str(HERE / "example.openui"))
    opts.add_argument("--interval", type=int, default=350)
    opts.add_argument("--gemini-source", help="Send this text file to Gemini using server-side environment settings.")
    args = opts.parse_args()
    app = QApplication(sys.argv[:1])
    app.setStyleSheet(STYLE)
    window = Window()
    window.show()
    if args.gemini_source:
        engine = window.engine = QProcess(window)
        import codecs
        decode = codecs.getincrementaldecoder("utf-8")()
        def consume():
            chunk = decode.decode(bytes(engine.readAllStandardOutput()))
            if chunk:
                window.feed(chunk)
        engine.readyReadStandardOutput.connect(consume)
        def ended(code, _status):
            consume()
            if code:
                window.status.setText("Gemini did not complete. Check the key, model and quota.")
            else:
                window.feed(decode.decode(b"", final=True), True)
        engine.finished.connect(ended)
        engine.start(shutil.which("node"), [str(HERE / "gemini.mjs"), args.gemini_source])
    else:
        with open(args.program, "rb") as f:
            raw = f.read(MAX + 1)
        if len(raw) > MAX:
            raise ValueError("Program exceeds 32 KiB.")
        lines = iter(raw.decode("utf-8").splitlines(keepends=True))
        timer = QTimer(window)
        def step():
            item = next(lines, None)
            if item is None:
                timer.stop()
                window.feed("", True)
            else:
                window.feed(item)
        timer.timeout.connect(step)
        timer.start(max(20, args.interval))
    code = app.exec()
    if window.parser.state() != QProcess.ProcessState.NotRunning:
        window.parser.kill()
        window.parser.waitForFinished(1000)
    return code

if __name__ == "__main__":
    sys.exit(main())
