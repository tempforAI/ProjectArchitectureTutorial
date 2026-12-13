from pathlib import Path

import pytest

import decide

SCENARIOS = Path(__file__).resolve().parent.parent / "scenarios.txt"


def load_scenarios():
    cases = []
    for line in SCENARIOS.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            answers, expected = (s.strip() for s in line.split("=>"))
            cases.append(([int(x) for x in answers.split(",")], expected))
    return cases


@pytest.fixture(scope="module")
def tree():
    return decide.load_tree()


def test_tree_structure_is_valid(tree):
    assert decide.validate(tree) == []


@pytest.mark.parametrize("answers,expected", load_scenarios())
def test_scenarios(tree, answers, expected):
    _, leaf = decide.walk(tree, answers)
    assert leaf.id == expected


def test_every_leaf_is_covered_by_a_scenario(tree):
    leaves = {n.id for n in tree.nodes.values() if n.is_leaf}
    covered = {expected for _, expected in load_scenarios()}
    assert leaves == covered, "每个结论都应该有一个典型场景"


def test_walk_rejects_bad_answers(tree):
    with pytest.raises(ValueError, match="超出范围"):
        decide.walk(tree, [9])
    with pytest.raises(ValueError, match="答案不够"):
        decide.walk(tree, [1])
    with pytest.raises(ValueError, match="多余"):
        decide.walk(tree, [1, 1, 1])


def test_validate_finds_broken_tree(tmp_path):
    bad = tmp_path / "bad.txt"
    bad.write_text("[start]\n问：选哪个？\n- 甲 -> a\n- 乙 -> missing\n[a]\n问：再选？\n- 回去 -> start\n- 也回去 -> start\n[orphan]\n结论：没人指向我\n",
                   encoding="utf-8")
    errors = decide.validate(decide.load_tree(bad))
    text = "\n".join(errors)
    assert "missing" in text
    assert "出现环" in text
    assert "orphan：从起点走不到" in text
    assert "缺少「为什么」" in text


def test_interactive_with_back_and_invalid_input(tree):
    inputs = iter(["x", "1", "b", "1", "2", "1"])
    out = []
    leaf = decide.interactive(tree, read=lambda _: next(inputs), write=out.append)
    assert leaf.id == "strategy"
    assert any("请输入 1 到" in s for s in out)
    assert any("策略模式" in s for s in out)


def test_cli_answers(capsys):
    assert decide.main(["--answers", "6,2"]) == 0
    assert "观察者" in capsys.readouterr().out
    assert decide.main(["--check"]) == 0
    assert "结构正常" in capsys.readouterr().out
