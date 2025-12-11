from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat, QFont, QColor
from PySide6.QtCore import QRegularExpression

class MarkdownHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)

        self.highlighting_rules = []

        # --- Formats ---
        
        # Headers (#, ##, ...)
        header_format = QTextCharFormat()
        header_format.setForeground(QColor("#569CD6")) # VSCode Blue
        header_format.setFontWeight(QFont.Bold)
        self.highlighting_rules.append((QRegularExpression(r"^#+.*"), header_format))

        # Variables {{ variable }}
        variable_format = QTextCharFormat()
        variable_format.setForeground(QColor("#9CDCFE")) # Light Blue
        variable_format.setFontWeight(QFont.Bold)
        self.highlighting_rules.append((QRegularExpression(r"\{\{.*?\}\}"), variable_format))

        # Code Blocks ``` ... ```
        # (Simplified: just highlights the delimiters)
        code_format = QTextCharFormat()
        code_format.setForeground(QColor("#CE9178")) # Orange/Red
        self.highlighting_rules.append((QRegularExpression(r"```.*"), code_format))
        
        # Inline Code ` ... `
        self.highlighting_rules.append((QRegularExpression(r"`[^`]*`"), code_format))

        # Bold **text**
        bold_format = QTextCharFormat()
        bold_format.setFontWeight(QFont.Bold)
        self.highlighting_rules.append((QRegularExpression(r"\*\*.*?\*\*"), bold_format))
        
        # Comments (if we supported them, maybe XML style or just anything?)
        # Let's ignore generic comments for now to keep it clean.

    def highlightBlock(self, text):
        for pattern, format in self.highlighting_rules:
            iterator = pattern.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), format)
