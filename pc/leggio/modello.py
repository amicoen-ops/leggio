"""Modello dati di Leggio: il file song.json (solo altezze reali, Concert pitch)."""
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

VERSIONE = 1


@dataclass
class Accordo:
    inizio: float
    fine: float
    simbolo: str  # "N" = nessun accordo

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Accordo":
        return cls(d["inizio"], d["fine"], d["simbolo"])


@dataclass
class Parola:
    testo: str
    inizio: float
    fine: float

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Parola":
        return cls(d["testo"], d["inizio"], d["fine"])


@dataclass
class Nota:
    midi: int
    inizio: float
    fine: float

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Nota":
        return cls(d["midi"], d["inizio"], d["fine"])


@dataclass
class NotaQ:
    """Nota quantizzata. La battuta parte da 1 al primo tempo forte
    (0 = anacrusi); pos e durata sono in unità di griglia.
    legata = True: la nota continua nella NotaQ successiva (legatura)."""
    midi: int | None  # None = pausa
    battuta: int
    pos: int
    durata: int
    legata: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "NotaQ":
        return cls(d["midi"], d["battuta"], d["pos"], d["durata"],
                   bool(d.get("legata", False)))


@dataclass
class Ritmo:
    bpm: float
    beats: list[float]
    downbeats: list[float]
    metro: int  # beat per battuta (3, 4, 6)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Ritmo":
        return cls(d["bpm"], list(d["beats"]), list(d["downbeats"]), d["metro"])


@dataclass
class Riga:
    parole: list[Parola]
    accordi: dict[int, str]  # indice parola -> simbolo
    strumentale: list[str] = field(default_factory=list)  # non vuoto = solo accordi

    def to_dict(self) -> dict:
        return {
            "parole": [p.to_dict() for p in self.parole],
            "accordi": {str(i): s for i, s in self.accordi.items()},
            "strumentale": list(self.strumentale),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Riga":
        return cls(
            [Parola.from_dict(p) for p in d["parole"]],
            {int(i): s for i, s in d["accordi"].items()},
            list(d["strumentale"]),
        )


@dataclass
class Traccia:
    """Una traccia audio del mixer (file in cartella della canzone)."""
    id: str
    nome: str
    file: str
    volume: float

    def to_dict(self) -> dict:
        return {"id": self.id, "nome": self.nome, "file": self.file,
                "volume": self.volume}

    @classmethod
    def from_dict(cls, d: dict) -> "Traccia":
        return cls(d["id"], d["nome"], d["file"], float(d.get("volume", 1.0)))


def tracce_predefinite(cori: bool, sax: bool) -> list[Traccia]:
    """Tracce iniziali del mixer, con i volumi predefiniti."""
    tracce = [Traccia("base_senza_sax", "Base senza sax", "base_senza_sax.mp3", 1.0)
              if sax else Traccia("base", "Base", "base.mp3", 1.0)]
    if sax:
        tracce.append(Traccia("sax", "Sax", "sax.mp3", 0.0))
    if cori:
        tracce.append(Traccia("voce_solista", "Voce solista", "voce_solista.mp3", 0.0))
        tracce.append(Traccia("cori", "Cori", "cori.mp3", 0.3))
    else:
        tracce.append(Traccia("voce", "Voce", "voce.mp3", 0.0))
    return tracce


@dataclass
class Song:
    versione: int
    id: str
    titolo: str
    artista: str
    durata: float
    tonalita: str
    ritmo: Ritmo
    accordi: list[Accordo]
    parole: list[Parola]
    righe: list[Riga]
    note: list[Nota]
    griglia: int
    fonte_testo: str = "voce"  # "incollato" | "lrclib" | "voce" (trascritto da Whisper)
    tracce: list[Traccia] = field(default_factory=list)
    # ottava dello spartito scelta a mano (strumento -> -2..+2); senza voce = automatica
    ottave: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "versione": self.versione,
            "id": self.id,
            "titolo": self.titolo,
            "artista": self.artista,
            "durata": self.durata,
            "tonalita": self.tonalita,
            "ritmo": self.ritmo.to_dict(),
            "accordi": [a.to_dict() for a in self.accordi],
            "parole": [p.to_dict() for p in self.parole],
            "righe": [r.to_dict() for r in self.righe],
            "note": [n.to_dict() for n in self.note],
            "griglia": self.griglia,
            "fonte_testo": self.fonte_testo,
            "tracce": [t.to_dict() for t in self.tracce],
            "ottave": dict(self.ottave),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Song":
        return cls(
            d["versione"], d["id"], d["titolo"], d["artista"], d["durata"],
            d["tonalita"],
            Ritmo.from_dict(d["ritmo"]),
            [Accordo.from_dict(a) for a in d["accordi"]],
            [Parola.from_dict(p) for p in d["parole"]],
            [Riga.from_dict(r) for r in d["righe"]],
            [Nota.from_dict(n) for n in d["note"]],
            d["griglia"],
            d.get("fonte_testo", "voce"),
            [Traccia.from_dict(t) for t in d.get("tracce", [])],
            {str(k): int(v) for k, v in (d.get("ottave") or {}).items()},
        )


def salva_json(song: Song, path) -> None:
    """Scrive la canzone in un file JSON."""
    Path(path).write_text(
        json.dumps(song.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )


def carica_json(path) -> Song:
    """Legge la canzone da un file JSON."""
    return Song.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
