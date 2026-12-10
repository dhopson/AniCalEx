import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from anical.db.playback import PlaybackRepository
from anical.domain.models import AnimeDraft
from anical.domain.playback import (
    Outcome,
    PlaybackConfig,
    PlaybackError,
    PlaybackMapping,
    Progress,
    build_launch,
    decide,
    error_message,
    expand_external,
    history_for,
    parse_history,
    parse_progress,
    pick_titles,
    sanitize_query,
)
from anical.playback import install_helpers

FAKE_ANI_CLI = str(Path(__file__).parent / "fake_ani_cli.py")
FAKE_MPV = str(Path(__file__).parent / "fake_mpv.py")
FAKE_CONFIG = PlaybackConfig(player=FAKE_MPV)
RED = "\033[1;31m{}\033[0m"


@pytest.fixture
def helpers(tmp_path):
    if os.name == "nt":
        pytest.skip("unpackaged helpers are scripts, which Windows can't run; the build's self-test covers them")
    return install_helpers(tmp_path / "helpers")


def launch_for(tmp_path, helpers, mapping=None, episode=5, config=FAKE_CONFIG, session=None, titles=()):
    session = session or tmp_path / "session"
    session.mkdir(exist_ok=True)
    mapping = mapping or PlaybackMapping(1, "Some Show")
    return build_launch(config, FAKE_ANI_CLI, mapping, episode, session, *helpers, os.environ.get("PATH", ""), titles)


def run(launch, answer=None, **fake_env):
    """Run the fake ani-cli with the launch's argv/env; optionally answer a pick request."""
    env = {**os.environ, **launch.env, **{f"FAKE_{k.upper()}": v for k, v in fake_env.items()}}
    process = subprocess.Popen(launch.argv, env=env, stderr=subprocess.PIPE, text=True)
    if answer is not None:
        choices = Path(launch.env["ANICAL_PICK_DIR"]) / "choices.json"
        deadline = time.monotonic() + 10
        while not choices.exists():
            assert time.monotonic() < deadline, "picker never asked"
            time.sleep(0.05)
        (Path(launch.env["ANICAL_PICK_DIR"]) / "answer.json").write_text(json.dumps({"index": answer}))
    _, stderr = process.communicate(timeout=20)
    progress = launch.progress_path.read_text() if launch.progress_path.exists() else None
    return process.returncode, parse_progress(progress), stderr


# Pure rules


@pytest.mark.parametrize(
    ("title", "query"),
    [
        ("Re:Zero − Starting Life", "Re Zero Starting Life"),
        ("Fate/stay night [UBW] & co?", "Fate stay night UBW co"),
        ("葬送のフリーレン", "葬送のフリーレン"),
        ("!!!", "!!!"),
    ],
)
def test_sanitize_query(title, query):
    assert sanitize_query(title) == query


def test_launch_uses_an_argument_vector(tmp_path, helpers):
    title = 'Show; rm -rf ~ $(id) `x` "q"'
    mapping = PlaybackMapping(1, title, "Chosen", episode_offset=12, mode="dub")
    config = PlaybackConfig(quality="720p", player="/opt/mpv")
    launch = launch_for(tmp_path, helpers, mapping, episode=3, config=config, titles=["Kōhen"])
    assert launch.argv == [FAKE_ANI_CLI, "--no-detach", "--exit-after-play", "--dub", "-q", "720p", "-e", "15", title]
    assert json.loads(launch.env["ANICAL_PICK_TITLES"]) == ["Kōhen"]
    assert launch.env["ANICAL_PICK_TITLES"].isascii()
    # Helpers are called by name from a folder put first on PATH.
    assert (launch.env["ANI_CLI_MENU"], launch.env["ANI_CLI_PLAYER"]) == ("anical-pick", "anical-mpv")
    assert launch.env["PATH"].split(os.pathsep)[0] == str(helpers[0])
    assert (launch.env["ANICAL_PLAYER"], launch.env["ANICAL_PLAYER_KIND"]) == ("/opt/mpv", "mpv")
    assert launch.env["ANICAL_PROGRESS_OUT"] == str(launch.progress_path)
    assert "ANI_CLI_PLAYER_FLAGS" not in launch.env


def test_windows_launch_runs_ani_cli_with_git_bash(tmp_path, helpers):
    config = PlaybackConfig(bash=r"C:\Program Files\Git\bin\bash.exe")
    launch = launch_for(tmp_path, helpers, episode=2, config=config)
    assert launch.argv[:2] == [r"C:\Program Files\Git\bin\bash.exe", FAKE_ANI_CLI]


def test_launch_rejects_unusable_input(tmp_path, helpers):
    with pytest.raises(PlaybackError, match="not a valid"):
        launch_for(tmp_path, helpers, PlaybackMapping(1, "x", episode_offset=-5), episode=3)


@pytest.mark.parametrize(
    ("exit_code", "progress", "stderr", "outcome"),
    [
        (0, Progress("eof", 94.9, 1400, 1420), "", Outcome.WATCHED),
        (0, Progress("quit", 91.0, 1300, 1420), "", Outcome.WATCHED),
        (0, Progress("quit", 42.0, 600, 1420), "", Outcome.PARTIAL),
        (0, Progress("quit", None, None, None), "", Outcome.PARTIAL),
        (2, Progress("error"), "", Outcome.FAILED),
        (1, None, RED.format("Invalid episode!"), Outcome.EPISODE_NOT_FOUND),
        (1, None, RED.format("Episode not released!"), Outcome.EPISODE_NOT_FOUND),
        (1, None, RED.format("No results found!"), Outcome.SHOW_NOT_FOUND),
        (1, None, RED.format("Invalid anime selection"), Outcome.CANCELLED),
        (0, None, "", Outcome.UNKNOWN),  # e.g. VLC: no progress reporter
        (1, None, "tput: unknown terminal\n" + RED.format("Blocked by cloudflare."), Outcome.FAILED),
    ],
)
def test_decide(exit_code, progress, stderr, outcome):
    assert decide(exit_code, progress, stderr).outcome is outcome


def test_launching_alone_never_counts_as_watched():
    assert decide(0, Progress("quit", 0.4, 5, 1400), "").outcome is Outcome.PARTIAL
    assert decide(0, None, "").outcome is not Outcome.WATCHED


def test_error_message_prefers_ani_cli_die_output():
    assert error_message("noise\n" + RED.format("Blocked by cloudflare.") + "\nmore noise") == "Blocked by cloudflare."
    assert error_message("\x1b[2Kplain failure\n") == "plain failure"
    assert error_message("") is None


@pytest.mark.parametrize("text", ["", "not json", "[]", '{"percent": 5}', '{"reason": 1}'])
def test_parse_progress_rejects_garbage(text):
    assert parse_progress(text) is None


def test_parse_progress_drops_bad_numbers():
    progress = parse_progress('{"reason":"quit","percent":-3,"position":"x","duration":1420.5}')
    assert progress == Progress("quit", None, None, 1420.5)


def test_history_parsing_and_matching():
    text = "5\tovergeared-10469\tOvergeared\nbroken line\n1\tfrieren-481\tFrieren: Beyond Journey's End\n"
    entries = parse_history(text)
    assert [e.anicli_id for e in entries] == ["overgeared-10469", "frieren-481"]
    assert history_for(entries, "  overgeared ").episode == "5"
    assert history_for(entries, None) is None
    assert history_for(entries, "Other") is None


# Picker and fake ani-cli end to end (real subprocesses, no network)


def test_single_result_needs_no_picker(tmp_path, helpers):
    code, progress, _ = run(launch_for(tmp_path, helpers), progress='{"reason":"eof","percent":95}')
    assert code == 0 and progress.reason == "eof"


def test_player_shim_starts_mpv_with_the_progress_script(tmp_path, helpers):
    # Paths with spaces were impossible with ANI_CLI_PLAYER_FLAGS; through the shim they work.
    session = tmp_path / "Application Support" / "session"
    session.mkdir(parents=True)
    log = tmp_path / "mpv.json"
    launch = launch_for(tmp_path, helpers, session=session)
    code, progress, _ = run(launch, progress='{"reason":"quit","percent":40}', mpv_log=str(log))
    assert code == 0 and progress.percent == 40
    args = json.loads(log.read_text())
    assert args[0] == f"--script={helpers[1]}"
    assert args[1] == f"--script-opts=anical-out={launch.progress_path}"
    assert args[2] == "--idle=no"  # mpv 0.42's GUI mode otherwise waits after the episode ends
    assert "--referrer=https://embed.example/" in args and args[-1] == "https://stream.example/ep.m3u8"


SHIM = Path(__file__).parent.parent / "anical" / "playback" / "data" / "anical-mpv.py"
MPV_ARGS = [
    "--referrer=https://embed.example/",
    "--audio-file=https://cdn.example/audio.m3u8",
    "--sub-file=https://cdn.example/subs.vtt",
    "--force-media-title=Show Episode 3",
    "https://stream.example/ep.m3u8",
]


def run_shim(kind, player, tmp_path, **env):
    """The shim as ani-cli starts it. Returns its exit code and the progress it left."""
    out = tmp_path / "progress.json"
    result = subprocess.run(
        [sys.executable, "-I", str(SHIM), *MPV_ARGS],
        env={**os.environ, "ANICAL_PLAYER": player, "ANICAL_PLAYER_KIND": kind, "ANICAL_PROGRESS_OUT": str(out), **env},
        capture_output=True,
        timeout=30,
        check=False,
    )
    return result.returncode, parse_progress(out.read_text()) if out.exists() else None


def fake_vlc(tmp_path) -> str:
    """The fake as a program the shim can start. Windows can't start a .py file,
    but it can start a .cmd, so the shim's VLC path is tested there too."""
    script = Path(__file__).parent / "fake_vlc.py"
    if os.name != "nt":
        return str(script)
    wrapper = tmp_path / "fake_vlc.cmd"
    wrapper.write_text(f'@echo off\n"{sys.executable}" "{script}" %*\nexit /b %errorlevel%\n')
    return str(wrapper)


VLC_PLAYING = '{"state": "playing", "time": 1368, "length": 1440, "position": 0.95}'


def test_vlc_gets_mpvs_options_translated_and_reports_progress(tmp_path):
    log = tmp_path / "vlc.jsonl"
    code, progress = run_shim(
        "vlc", fake_vlc(tmp_path), tmp_path, FAKE_VLC_LOG=str(log), FAKE_VLC_STATUS=VLC_PLAYING, FAKE_VLC_SECONDS="1.5"
    )
    assert code == 0
    assert progress == Progress("quit", 95.0, 1368.0, 1440.0)
    assert decide(code, progress, "").outcome is Outcome.WATCHED
    args = json.loads(log.read_text())
    assert "--http-host=127.0.0.1" in args  # loopback only
    for expected in ("--play-and-exit", "--http-referrer=https://embed.example/", "--meta-title=Show Episode 3"):
        assert expected in args
    assert args[-2:] == [
        "https://stream.example/ep.m3u8",
        ":input-slave=https://cdn.example/audio.m3u8#https://cdn.example/subs.vtt",
    ]
    assert not any(a.startswith(("--referrer", "--sub-file", "--force-media-title")) for a in args)


def test_vlc_is_asked_directly_even_with_a_proxy_configured(tmp_path):
    code, progress = run_shim(
        "vlc",
        fake_vlc(tmp_path),
        tmp_path,
        FAKE_VLC_STATUS=VLC_PLAYING,
        FAKE_VLC_SECONDS="1.5",
        http_proxy="http://127.0.0.1:9",
        HTTP_PROXY="http://127.0.0.1:9",
        no_proxy="",
        NO_PROXY="",
    )
    assert code == 0 and progress == Progress("quit", 95.0, 1368.0, 1440.0)


def test_a_last_reading_near_the_end_counts_as_played_to_the_end(tmp_path):
    # Readings are half a second apart, which is a lot of a short video.
    status = '{"state": "playing", "time": 4, "length": 6, "position": 0.7}'
    code, progress = run_shim("vlc", fake_vlc(tmp_path), tmp_path, FAKE_VLC_STATUS=status, FAKE_VLC_SECONDS="1.5")
    assert progress.reason == "eof" and decide(code, progress, "").outcome is Outcome.WATCHED


def test_vlc_that_never_played_is_a_failure(tmp_path):
    status = '{"state": "stopped", "time": 0, "length": 0, "position": 0}'
    code, progress = run_shim("vlc", fake_vlc(tmp_path), tmp_path, FAKE_VLC_STATUS=status, FAKE_VLC_SECONDS="1.5")
    assert decide(code, progress, "").outcome is Outcome.FAILED


def test_vlc_without_a_web_interface_still_plays_and_the_user_is_asked(tmp_path):
    log = tmp_path / "vlc.jsonl"
    code, progress = run_shim("vlc", fake_vlc(tmp_path), tmp_path, FAKE_VLC_LOG=str(log), FAKE_VLC_NO_HTTP="1")
    assert code == 0 and progress is None
    assert decide(code, progress, "").outcome is Outcome.UNKNOWN
    first, second = (json.loads(line) for line in log.read_text().splitlines())
    assert any(a.startswith("--http-password=") for a in first)
    assert not any(a.startswith("--http-") and a != "--http-referrer=https://embed.example/" for a in second)


def test_vlc_that_ends_at_once_couldnt_open_the_stream(tmp_path):
    code, progress = run_shim("vlc", fake_vlc(tmp_path), tmp_path, FAKE_VLC_SILENT="1", FAKE_VLC_SECONDS="0.2")
    assert code == 0  # as real VLC does for a stream it can't open
    assert decide(code, progress, "").outcome is Outcome.FAILED


@pytest.mark.skipif(not hasattr(socket, "AF_UNIX"), reason="IINA is macOS only; the test needs Unix sockets")
def test_iina_gets_mpvs_options_translated_and_ends_when_its_mpv_goes_idle(tmp_path):
    log = tmp_path / "iina.json"
    fake = str(Path(__file__).parent / "fake_iina.py")
    code, progress = run_shim("iina", fake, tmp_path, FAKE_IINA_LOG=str(log))
    assert code == 0  # the fake exits 3 unless the shim ended it
    assert progress == Progress("quit", 95.0, 1368.0, 1440.0)
    args = json.loads(log.read_text())
    assert args[1:3] == ["--no-stdin", "--keep-running"]
    assert "--mpv-referrer=https://embed.example/" in args
    assert "--mpv-sub-files=https\\://cdn.example/subs.vtt" in args  # mpv splits this list on ":"
    assert "--mpv-force-media-title=Show Episode 3" in args
    assert args[-1] == "https://stream.example/ep.m3u8"


@pytest.mark.parametrize("kind", ["mpv", "vlc", "iina"])
def test_a_missing_player_is_reported_with_127(kind, tmp_path):
    code, progress = run_shim(kind, str(tmp_path / "no-such-player"), tmp_path)
    assert code == 127 and progress is None


def test_player_exit_status_comes_back(tmp_path, helpers):
    code, progress, _ = run(launch_for(tmp_path, helpers), exit="3")
    assert code == 3 and progress is None


def test_remembered_title_is_picked_automatically(tmp_path, helpers):
    mapping = PlaybackMapping(1, "Show", result_title="Show Season 2")
    code, progress, _ = run(
        # "Show" is also listed, but the remembered result is the stronger name.
        launch_for(tmp_path, helpers, mapping, titles=pick_titles(mapping, AnimeDraft(title="Show"))),
        results="Show|Show Season 2|Show Movie",
        progress='{"reason":"quit","percent":10}',
    )
    assert code == 0 and progress.percent == 10
    assert not (tmp_path / "session" / "choices.json").exists()


def test_ambiguous_results_ask_the_app(tmp_path, helpers):
    launch = launch_for(tmp_path, helpers)
    code, progress, _ = run(launch, answer="2", results="A|B", progress='{"reason":"eof"}')
    assert code == 0 and progress.reason == "eof"
    asked = json.loads((tmp_path / "session" / "choices.json").read_text())
    assert [c["title"] for c in asked["choices"]] == ["A", "B"]


def test_cancelled_pick_stops_ani_cli(tmp_path, helpers):
    launch = launch_for(tmp_path, helpers)
    env = {**os.environ, **launch.env, "FAKE_RESULTS": "A|B"}
    process = subprocess.Popen(launch.argv, env=env, stderr=subprocess.PIPE, text=True)
    choices = Path(launch.env["ANICAL_PICK_DIR"]) / "choices.json"
    deadline = time.monotonic() + 10
    while not choices.exists():
        assert time.monotonic() < deadline, "picker never asked"
        time.sleep(0.05)
    (choices.parent / "answer.json").write_text('{"index": null}')
    _, stderr = process.communicate(timeout=20)
    assert decide(process.returncode, None, stderr).outcome is Outcome.CANCELLED


def test_unreleased_episode(tmp_path, helpers):
    code, progress, stderr = run(launch_for(tmp_path, helpers, episode=13), episodes="12")
    assert decide(code, progress, stderr).outcome is Outcome.EPISODE_NOT_FOUND


def test_picker_quits_ani_cli_menu_after_non_mpv_playback(helpers):
    picker = helpers[0] / "anical-pick"
    reply = subprocess.run(
        [str(picker), "Playing episode 5 of Show... "], input="next\nreplay\nquit\n", capture_output=True, text=True
    )
    assert reply.stdout.strip() == "quit"


def test_picker_reads_and_answers_utf8(tmp_path, helpers):
    # The picker forces UTF-8 itself; Windows would otherwise use the console code page.
    env = {**os.environ, "ANICAL_PICK_TITLES": json.dumps(["Spike Show: Kōhen"])}
    reply = subprocess.run(
        [str(helpers[0] / "anical-pick"), "Select anime: "],
        input="1 Spike Show\n2 Spike Show: Kōhen\n".encode(),
        capture_output=True,
        env=env,
    )
    assert reply.stdout == "2 Spike Show: Kōhen\n".encode()


# What ani-cli 5.2 lists for "Sekai Saikyou no Majo Hajimemashita": English labels, fuzzy matches.
WITCH_RESULTS = "1 The World's Strongest Witch\n2 I Parry Everything\n3 The World's Strongest Rearguard\n"


def pick(tmp_path, helpers, results, titles):
    """The picker's answer, or None if it asked the user instead."""
    env = {**os.environ, "ANICAL_PICK_TITLES": json.dumps(titles), "ANICAL_PICK_DIR": str(tmp_path)}
    process = subprocess.Popen(
        [str(helpers[0] / "anical-pick"), "Select anime: "],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=env,
        text=True,
        encoding="utf-8",
    )
    process.stdin.write(results)
    process.stdin.close()
    deadline = time.monotonic() + 10
    while process.poll() is None:
        if (tmp_path / "choices.json").exists():
            (tmp_path / "answer.json").write_text('{"index": null}')
            process.wait(10)
            return None
        assert time.monotonic() < deadline, "picker neither answered nor asked"
        time.sleep(0.05)
    return process.stdout.read().strip() or None


def test_picker_answers_with_the_english_title(tmp_path, helpers):
    titles = pick_titles(
        PlaybackMapping(1, "Sekai Saikyou no Majo Hajimemashita"),
        AnimeDraft(title="Sekai Saikyou no Majo, Hajimemashita", title_en="The World's Strongest Witch"),
    )
    assert pick(tmp_path, helpers, WITCH_RESULTS, titles) == "1 The World's Strongest Witch"


def test_picker_prefers_the_remembered_result(tmp_path, helpers):
    titles = ["The World's Strongest Rearguard", "The World's Strongest Witch"]
    assert pick(tmp_path, helpers, WITCH_RESULTS, titles) == "3 The World's Strongest Rearguard"


def test_picker_falls_through_a_name_ani_cli_no_longer_lists(tmp_path, helpers):
    # A romaji result title remembered before ani-cli 5.2 started labelling results in English.
    titles = ["Sekai Saikyou no Majo, Hajimemashita (12 episodes)", "The World's Strongest Witch"]
    assert pick(tmp_path, helpers, WITCH_RESULTS, titles) == "1 The World's Strongest Witch"


def test_picker_asks_when_the_strongest_matching_name_is_ambiguous(tmp_path, helpers):
    results = "1 Hunter x Hunter\n2 Hunter x Hunter!\n3 Hunter x Hunter (2011)\n"
    # "Hunter x Hunter (2011)" would match once, but a stronger name already matched twice.
    assert pick(tmp_path, helpers, results, ["Hunter x Hunter", "Hunter x Hunter (2011)"]) is None
    assert (tmp_path / "choices.json").exists()


def test_picker_ignores_punctuation_and_case(tmp_path, helpers):
    assert pick(tmp_path, helpers, WITCH_RESULTS, ["the world’s strongest  witch"]) == "1 The World's Strongest Witch"


def test_picker_asks_without_names(tmp_path, helpers):
    assert pick(tmp_path, helpers, WITCH_RESULTS, ["", "!!!"]) is None


def test_pick_titles_order_and_duplicates():
    anime = AnimeDraft(title="Romaji", title_en="English", title_ja="日本語", synonyms=("Alt", "English"))
    assert pick_titles(PlaybackMapping(1, "q", "Chosen"), anime) == ["Chosen", "English", "Romaji", "Alt"]
    assert pick_titles(PlaybackMapping(1, "q", " Romaji "), AnimeDraft(title="Romaji")) == ["Romaji"]


# Link or command ("external")

VALUES = {"title": "Re:Zero & Co", "query": "Re Zero Co", "episode": "3", "mal_id": "31240"}


def test_external_link_encodes_values():
    target = expand_external("https://example.org/search?q={title}&ep={episode}&id={mal_id}", VALUES)
    assert target.url == "https://example.org/search?q=Re%3AZero%20%26%20Co&ep=3&id=31240" and target.argv is None


def test_external_command_keeps_each_value_in_its_argument():
    target = expand_external('vlc "/media/anime/{title}/{episode}.mkv" --fullscreen', VALUES)
    assert target.argv == ["vlc", "/media/anime/Re:Zero & Co/3.mkv", "--fullscreen"]
    hostile = expand_external("player {title}", {**VALUES, "title": "x; rm -rf ~ $(id)"})
    assert hostile.argv == ["player", "x; rm -rf ~ $(id)"]  # no shell, one argument


def test_external_command_with_windows_paths():
    target = expand_external(r'"C:\Program Files\VLC\vlc.exe" "D:\Anime\{title}\{episode}.mkv"', VALUES, windows=True)
    assert target.argv == [r"C:\Program Files\VLC\vlc.exe", r"D:\Anime\Re:Zero & Co\3.mkv"]
    assert expand_external(r"C:\tools\player.exe {episode}", VALUES, windows=True).argv == [r"C:\tools\player.exe", "3"]


@pytest.mark.parametrize("template", ["", "   ", 'vlc "unclosed'])
def test_external_rejects_unusable_templates(template):
    with pytest.raises(PlaybackError):
        expand_external(template, VALUES)


# Repository


def test_mappings_and_sessions(repo, conn, clock):
    anime_id = repo.create_anime(AnimeDraft(title="Show", total_episodes=2))
    playback = PlaybackRepository(conn, clock)
    assert playback.mapping(anime_id) is None
    playback.save_mapping(PlaybackMapping(anime_id, " Show ", "Show (TV)", 12, "dub"))
    assert playback.mapping(anime_id) == PlaybackMapping(anime_id, "Show", "Show (TV)", 12, "dub")
    with pytest.raises(ValueError):
        playback.save_mapping(PlaybackMapping(anime_id, "   "))

    episode_id = repo.episodes(anime_id).episodes[0].id
    finished = playback.start_session(episode_id)
    playback.finish_session(finished, 0, "eof", 95.0, None)
    playback.start_session(episode_id)  # never finished: AniCal quit mid-playback
    assert playback.close_interrupted() == 1
    reasons = [r[0] for r in conn.execute("SELECT end_reason FROM playback_session ORDER BY id")]
    assert reasons == ["eof", "interrupted"]
    playback.delete_mapping(anime_id)
    assert playback.mapping(anime_id) is None
