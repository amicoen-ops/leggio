"""Download dei pesi: controllo sha256, niente file a metà, estrazione dallo zip."""
import hashlib
import zipfile

import pytest

from leggio import scarica_modelli as sm


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def test_scarica_e_controlla(tmp_path):
    sorgente = tmp_path / "peso.bin"
    sorgente.write_bytes(b"pesi" * 1000)
    dest = tmp_path / "modelli" / "peso.pt"
    righe = []
    sm.scarica(sorgente.as_uri(), dest, _sha(sorgente.read_bytes()), righe.append)
    assert dest.read_bytes() == sorgente.read_bytes()
    sm.scarica(sorgente.as_uri(), dest, _sha(sorgente.read_bytes()), righe.append)
    assert "già presente" in righe[-1]
    assert [p.name for p in dest.parent.iterdir()] == ["peso.pt"]


def test_sha_sbagliato_niente_file(tmp_path):
    sorgente = tmp_path / "peso.bin"
    sorgente.write_bytes(b"altro")
    dest = tmp_path / "m" / "peso.pt"
    with pytest.raises(sm.ErroreDownload, match="non è quello atteso"):
        sm.scarica(sorgente.as_uri(), dest, "0" * 64, lambda *_: None)
    assert list(dest.parent.iterdir()) == []


def test_indirizzo_che_non_risponde(tmp_path):
    with pytest.raises(sm.ErroreDownload, match="download non riuscito"):
        sm.scarica((tmp_path / "manca.bin").as_uri(), tmp_path / "x.pt", "0" * 64, lambda *_: None)


def test_estrai_dallo_zip(tmp_path):
    z = tmp_path / "rmvpe.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("rmvpe/model.pt", b"modello")
    dest = tmp_path / "rmvpe.pt"
    sm.estrai(z, "model.pt", dest, _sha(b"modello"))
    assert dest.read_bytes() == b"modello"
    with pytest.raises(sm.ErroreDownload):
        sm.estrai(z, "model.pt", tmp_path / "b.pt", "0" * 64)
    assert not (tmp_path / "b.pt").exists()


def test_comando_modelli_esiste():
    from leggio.__main__ import main
    with pytest.raises(SystemExit) as e:
        main(["modelli", "--help"])
    assert e.value.code == 0
