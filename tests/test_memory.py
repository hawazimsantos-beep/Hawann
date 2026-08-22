import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from memory import Memory, _fts_query


def fresh():
    return Memory(os.path.join(tempfile.mkdtemp(), "t.db"))


def test_remember_and_recall():
    m = fresh()
    m.remember("O usuário prefere café sem açúcar pela manhã")
    m.remember("A reunião semanal de engenharia é na terça")
    hits = m.recall("café")
    assert len(hits) == 1 and "açúcar" in hits[0].content, hits
    assert m.recall("reunião")[0].content.startswith("A reunião")


def test_recall_ranks_by_relevance():
    # Documentos de tamanho parecido: quem cita o termo mais vezes vence.
    # (bm25 normaliza por tamanho, então comparar docs curtos com longos
    # mediria o comprimento, não a relevância.)
    m = fresh()
    m.remember("o cachorro dorme muito bem no sofá da sala")
    m.remember("o cachorro late e o cachorro corre pela sala")
    top = m.recall("cachorro")[0]
    assert "late" in top.content, top


def test_recall_survives_punctuation():
    # Aspas, '*' e '-' são sintaxe no FTS5 e derrubariam a query crua.
    m = fresh()
    m.remember("prazo do relatório é sexta")
    for q in ['"prazo"', "prazo*", "-prazo", "prazo -- OR", "  ", "!!!"]:
        m.recall(q)  # não pode lançar
    assert m.recall('"prazo"')[0].content.startswith("prazo")
    assert m.recall("!!!") == []


def test_forget_removes_from_index():
    m = fresh()
    fid = m.remember("segredo bem guardado")
    assert m.recall("segredo")
    assert m.forget(fid) is True
    assert m.recall("segredo") == []
    assert m.forget(fid) is False


def test_update_keeps_index_in_sync():
    m = fresh()
    fid = m.remember("valor antigo")
    m.conn.execute("UPDATE facts SET content='valor novo' WHERE id=?", (fid,))
    m.conn.commit()
    assert m.recall("novo") and not m.recall("antigo")


def test_tasks():
    m = fresh()
    tid = m.add_task("comprar leite", priority="alta", due="2026-09-01")
    assert [t.title for t in m.open_tasks()] == ["comprar leite"]
    assert m.complete_task(tid) is True
    assert m.open_tasks() == []


def test_empty_content_rejected():
    m = fresh()
    try:
        m.remember("   ")
    except ValueError:
        return
    raise AssertionError("deveria ter lançado ValueError")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} testes passaram")
