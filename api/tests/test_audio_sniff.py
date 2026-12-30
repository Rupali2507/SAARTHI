from api.app.services.audio_service import sniff_mime


def test_webm_is_recognised_by_its_first_bytes():
    assert sniff_mime(b"\x1a\x45\xdf\xa3" + b"\x00" * 20) == "audio/webm"


def test_ogg_wav_and_mp4_are_recognised():
    assert sniff_mime(b"OggS" + b"\x00" * 20) == "audio/ogg"
    assert sniff_mime(b"RIFF\x00\x00\x00\x00WAVEfmt ") == "audio/wav"
    assert sniff_mime(b"\x00\x00\x00\x18ftypmp42") == "audio/mp4"


def test_other_files_are_not_mistaken_for_audio():
    assert sniff_mime(b"%PDF-1.7 hello") is None
    assert sniff_mime(b"") is None
