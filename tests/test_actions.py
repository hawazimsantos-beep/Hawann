import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from actions import Action, Registry, browse_url, parse


def test_plain_text_has_no_actions():
    spoken, acts = parse("Bom dia. Tudo funcionando dentro do normal.")
    assert acts == []
    assert spoken == "Bom dia. Tudo funcionando dentro do normal."


def test_action_is_stripped_from_speech():
    spoken, acts = parse("Abrindo agora.\n[ACTION:BROWSE] youtube.com")
    assert spoken == "Abrindo agora."          # o usuário não ouve a etiqueta
    assert acts == [Action("BROWSE", "youtube.com")]


def test_multiple_actions_in_order():
    _, acts = parse("ok\n[ACTION:REMEMBER] gosto de chá\n[ACTION:ADD_TASK] comprar chá")
    assert [a.name for a in acts] == ["REMEMBER", "ADD_TASK"]
    assert acts[0].argument == "gosto de chá"


def test_unknown_tag_is_dropped_not_spoken():
    spoken, acts = parse("certo\n[ACTION:LAUNCH_MISSILES] agora")
    assert acts == []
    assert "LAUNCH_MISSILES" not in spoken and spoken == "certo"


def test_tag_inside_sentence_is_not_an_action():
    # A etiqueta precisa começar a linha; menção no meio da frase é texto.
    spoken, acts = parse("Eu usaria [ACTION:BUILD] para isso.")
    assert acts == []
    assert spoken == "Eu usaria [ACTION:BUILD] para isso."


def test_action_without_argument():
    _, acts = parse("[ACTION:RESEARCH]")
    assert acts == [Action("RESEARCH", "")]


def test_blank_lines_collapse():
    spoken, _ = parse("um\n\n[ACTION:BROWSE] x\n\ndois")
    assert spoken == "um\n\ndois"


def test_browse_url_forms():
    assert browse_url("https://a.com/b") == "https://a.com/b"
    assert browse_url("example.com") == "https://example.com"
    assert browse_url("receita de bolo") == "https://www.google.com/search?q=receita+de+bolo"
    # Acentos e '&' precisam ser escapados, senão quebram a query.
    assert browse_url("café & leite") == "https://www.google.com/search?q=caf%C3%A9+%26+leite"


def test_browse_url_rejects_empty():
    try:
        browse_url("   ")
    except ValueError:
        return
    raise AssertionError("deveria ter lançado ValueError")


def test_registry_dispatch_and_missing_handler():
    reg = Registry()
    reg.register("BROWSE", lambda arg: f"abri {arg}")
    assert reg.dispatch(Action("BROWSE", "x")) == "abri x"
    try:
        reg.dispatch(Action("BUILD", "y"))
    except KeyError:
        return
    raise AssertionError("deveria ter lançado KeyError")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} testes passaram")
