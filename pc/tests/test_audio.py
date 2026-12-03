"""Test della decodifica audio (audio sintetico, ffmpeg per gli altri formati)."""
import subprocess

import imageio_ffmpeg
import numpy as np
import pytest
import soundfile as sf

from leggio.audio import ErroreAudio, decodifica, in_mp3


def _sinusoide(sr: int, secondi: float) -> np.ndarray:
    t = np.arange(int(sr * secondi)) / sr
    return (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)


def _converti(sorgente, dest):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(sorgente), str(dest)], check=True)


def test_mono_48k_diventa_stereo_44k(tmp_path):
    sorgente = tmp_path / "in.wav"
    sf.write(str(sorgente), _sinusoide(48000, 12.0), 48000)
    durata = decodifica(sorgente, tmp_path / "o.wav")
    info = sf.info(str(tmp_path / "o.wav"))
    assert durata == pytest.approx(12.0, abs=0.05)
    assert info.samplerate == 44100
    assert info.channels == 2
    assert info.subtype == "PCM_16"


@pytest.mark.parametrize("estensione", ["ogg", "m4a"])
def test_ogg_e_m4a_accettati(tmp_path, estensione):
    wav = tmp_path / "in.wav"
    sf.write(str(wav), _sinusoide(44100, 11.0), 44100)
    sorgente = tmp_path / f"in.{estensione}"
    _converti(wav, sorgente)
    durata = decodifica(sorgente, tmp_path / "o.wav")
    assert durata == pytest.approx(11.0, abs=0.2)


def test_file_corrotto_errore_italiano(tmp_path):
    (tmp_path / "x.mp3").write_bytes(b"non audio")
    with pytest.raises(ErroreAudio, match="non leggibile"):
        decodifica(tmp_path / "x.mp3", tmp_path / "o.wav")


def test_file_inesistente_errore_italiano(tmp_path):
    with pytest.raises(ErroreAudio, match="non leggibile"):
        decodifica(tmp_path / "manca.mp3", tmp_path / "o.wav")


def test_troppo_corta(tmp_path):
    sorgente = tmp_path / "in.wav"
    sf.write(str(sorgente), _sinusoide(44100, 5.0), 44100)
    with pytest.raises(ErroreAudio, match="troppo corta"):
        decodifica(sorgente, tmp_path / "o.wav")


def test_in_mp3(tmp_path):
    wav = tmp_path / "in.wav"
    sf.write(str(wav), np.stack([_sinusoide(44100, 3.0)] * 2, axis=1), 44100)
    mp3 = tmp_path / "o.mp3"
    in_mp3(wav, mp3, kbps=128)
    assert mp3.stat().st_size > 1000
    assert sf.info(str(mp3)).duration == pytest.approx(3.0, abs=0.1)


def test_in_mp3_errore(tmp_path):
    with pytest.raises(ErroreAudio, match="MP3"):
        in_mp3(tmp_path / "manca.wav", tmp_path / "o.mp3")


def test_assicura_ffmpeg_senza_ffmpeg_sul_path(tmp_path, monkeypatch):
    import os
    import shutil

    from leggio.audio import assicura_ffmpeg

    vuota = tmp_path / "vuota"
    vuota.mkdir()
    monkeypatch.setenv("PATH", str(vuota))
    assert shutil.which("ffmpeg") is None
    exe = assicura_ffmpeg(tmp_path / "ff")
    trovato = shutil.which("ffmpeg")
    assert trovato is not None and os.path.samefile(trovato, exe)
    assert os.environ["PATH"].split(os.pathsep) == [str(tmp_path / "ff"), str(vuota)]
    r = subprocess.run([trovato, "-version"], capture_output=True, text=True)
    assert r.returncode == 0 and "ffmpeg" in r.stdout
    # idempotente: niente doppioni nel PATH, stesso file
    assert assicura_ffmpeg(tmp_path / "ff") == exe
    assert os.environ["PATH"].split(os.pathsep) == [str(tmp_path / "ff"), str(vuota)]


def test_assicura_ffmpeg_aggiorna_pydub(tmp_path, monkeypatch):
    pydub = pytest.importorskip("pydub")
    from leggio.audio import assicura_ffmpeg

    monkeypatch.setattr(pydub.AudioSegment, "converter", "ffmpeg")
    monkeypatch.setenv("PATH", str(tmp_path))
    exe = assicura_ffmpeg(tmp_path / "ff")
    assert pydub.AudioSegment.converter == str(exe)
