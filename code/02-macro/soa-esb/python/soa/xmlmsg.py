"""最简单的 XML ⇄ dict 转换。总线和 ERP 都用它；真实的 ESB 会用 XSLT、映射工具来做。"""
import xml.etree.ElementTree as ET


def to_xml(root: str, fields: dict) -> str:
    el = ET.Element(root)
    for k, v in fields.items():
        ET.SubElement(el, k).text = str(v).lower() if isinstance(v, bool) else str(v)
    return ET.tostring(el, encoding="unicode")


def from_xml(text: str) -> tuple[str, dict]:
    el = ET.fromstring(text)
    out = {}
    for child in el:
        v = child.text or ""
        if v in ("true", "false"):
            out[child.tag] = v == "true"
        elif v.lstrip("-").isdigit():
            out[child.tag] = int(v)
        else:
            out[child.tag] = v
    return el.tag, out
