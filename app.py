import streamlit as st
import pandas as pd
from datetime import date

# -----------------------------
# 基本設定
# -----------------------------
st.set_page_config(
    page_title="Golf Pingpong Lite",
    page_icon="⛳",
    layout="centered",
)

# -----------------------------
# 初期化
# -----------------------------
if "config_done" not in st.session_state:
    st.session_state.config_done = False

if "players_df" not in st.session_state:
    st.session_state.players_df = None

# -----------------------------
# ユーティリティ
# -----------------------------
PAGE_SIZE = 20  # 20人ごとにページ分割


def init_players_df(n_players: int, handicap_mode: bool):
    """プレイヤー用の空データフレームを作成"""
    df = pd.DataFrame(
        {
            "名前": [f"Player{i+1}" for i in range(n_players)],
            "INスコア": [None] * n_players,
            "OUTスコア": [None] * n_players,
        }
    )
    # ハンデ列は常に持っておく（あとから追加用）
    df["INハンデ"] = 0
    df["OUTハンデ"] = 0
    return df


def calc_rankings(df: pd.DataFrame):
    """トータルスコア・ハンデ込みスコア・順位を計算"""
    work = df.copy()

    # 数値変換
    for col in ["INスコア", "OUTスコア", "INハンデ", "OUTハンデ"]:
        work[col] = pd.to_numeric(work[col], errors="coerce")

    # トータル（グロス）
    work["TOTAL"] = work["INスコア"] + work["OUTスコア"]

    # ハンデ合計 & ネット
    work["ハンデ計"] = work["INハンデ"] + work["OUTハンデ"]
    work["NET"] = work["TOTAL"] - work["ハンデ計"]

    # 有効データだけで順位付け
    gross_valid = work.dropna(subset=["TOTAL"]).copy()
    net_valid = work.dropna(subset=["NET"]).copy()

    gross_valid["グロス順位"] = gross_valid["TOTAL"].rank(method="min", ascending=True)
    net_valid["ハンデ順位"] = net_valid["NET"].rank(method="min", ascending=True)

    return work, net_valid, gross_valid


def get_share_text(
    mode_title: str,
    tournament_name: str,
    memo: str,
    play_date: date,
    player_row: pd.Series,
):
    """SNS 共有用テキストを生成"""
    name = player_row["名前"]
    in_s = player_row["INスコア"]
    out_s = player_row["OUTスコア"]
    total = player_row["TOTAL"]
    net = player_row["NET"]
    gross_rank = player_row.get("グロス順位", None)
    net_rank = player_row.get("ハンデ順位", None)

    lines = []
    lines.append(f"🏆 {mode_title}")
    if tournament_name:
        lines.append(f"🏌️‍♂️ {tournament_name}")
    if memo:
        lines.append(f"📝 {memo}")
    lines.append(f"📅 {play_date.strftime('%Y/%m/%d')}")
    lines.append("")
    lines.append(f"⛳ {name}")
    lines.append(f"IN: {in_s} / OUT: {out_s}")
    lines.append(f"TOTAL: {total}")

    if pd.notna(net):
        lines.append(f"NET: {net}")

    if pd.notna(net_rank):
        lines.append(f"ハンデ順位: 第{int(net_rank)}位")
    if pd.notna(gross_rank):
        lines.append(f"グロス順位: 第{int(gross_rank)}位")

    lines.append("")
    lines.append("#ゴルフ #スコア #自己ベストかも？")

    return "\n".join(lines)


# -----------------------------
# ① スタート画面（設定）
# -----------------------------
st.title("⛳ Golf Pingpong Lite")

if not st.session_state.config_done:
    st.subheader("大会の設定")

    with st.form("config_form"):
        col_left, col_right = st.columns(2)
        with col_left:
            tournament_name = st.text_input("大会名（任意）", value="")
            memo = st.text_area("メモ（ゴルフ場名・天気・仲間の名前など自由に）", height=80)
        with col_right:
            play_date = st.date_input("日付", value=date.today())
            n_players = st.slider("参加人数", min_value=1, max_value=100, value=8, step=1)

            mode = st.radio("方式", ("ハンデありモード", "ハンデなしモード"))

        submitted = st.form_submit_button("スコア入力を始める ▶")

    if submitted:
        st.session_state.config_done = True
        st.session_state.tournament_name = tournament_name
        st.session_state.memo = memo
        st.session_state.play_date = play_date
        st.session_state.n_players = n_players
        st.session_state.mode = mode
        st.session_state.players_df = init_players_df(
            n_players=n_players,
            handicap_mode=(mode == "ハンデありモード"),
        )
        st.experimental_rerun()

# -----------------------------
# ② スコア入力画面
# -----------------------------
if st.session_state.config_done and st.session_state.players_df is not None:
    st.caption("※ 上の「⛳ Golf Pingpong Lite」を押すと設定に戻れます。")

    tournament_name = st.session_state.tournament_name
    memo = st.session_state.memo
    play_date = st.session_state.play_date
    n_players = st.session_state.n_players
    mode = st.session_state.mode

    st.subheader("スコア入力")

    # 20人ごとページ分割
    n_pages = (n_players - 1) // PAGE_SIZE + 1
    page = st.number_input(
        "表示するページ（20人ごと）",
        min_value=1,
        max_value=n_pages,
        value=1,
        step=1,
    )

    start_idx = (page - 1) * PAGE_SIZE
    end_idx = min(start_idx + PAGE_SIZE, n_players)

    st.write(f"👥 表示中：{start_idx+1}〜{end_idx}人目（全{n_players}人）")

    df = st.session_state.players_df.copy()
    view = df.iloc[start_idx:end_idx].copy()

    # ハンデなしモードの場合でも、ここでハンデを入れれば
    # 「後からハンデあり順位も見れる」ようにしておく
    editable_cols = ["名前", "INスコア", "OUTスコア", "INハンデ", "OUTハンデ"]

    st.info(
        "・名前を入力（上書きOK）\n"
        "・IN / OUT スコアを入力\n"
        "・必要なら IN / OUT ハンデも入力（あとからでもOK）"
    )

    edited_view = st.data_editor(
        view[editable_cols],
        num_rows="fixed",
        use_container_width=True,
        key=f"editor_page_{page}",
    )

    # 編集結果を元の df に反映
    df.iloc[start_idx:end_idx, df.columns.get_indexer(editable_cols)] = edited_view[editable_cols]
    st.session_state.players_df = df

    # -----------------------------
    # ③ 集計・順位表示
    # -----------------------------
    st.subheader("結果（リアルタイム集計）")

    work, net_valid, gross_valid = calc_rankings(st.session_state.players_df)

    # ハンデあり順位（先に表示）
    show_net = len(net_valid) > 0 and net_valid["ハンデ計"].abs().sum() != 0

    if show_net:
        st.markdown("### 🥇 ハンデあり順位（NET小さい順）")
        net_sorted = net_valid.sort_values(["NET", "名前"])
        net_table = net_sorted[["名前", "INスコア", "OUTスコア", "INハンデ", "OUTハンデ", "TOTAL", "NET", "ハンデ順位"]]
        st.dataframe(net_table.reset_index(drop=True), use_container_width=True)
    else:
        if mode == "ハンデありモード":
            st.warning("ハンデが入力されていないため、ハンデあり順位はまだ計算できません。")

    # ハンデなし順位（TOTALのみ）
    st.markdown("### 🥈 ハンデなし順位（TOTAL小さい順）")
    if len(gross_valid) > 0:
        gross_sorted = gross_valid.sort_values(["TOTAL", "名前"])
        gross_table = gross_sorted[["名前", "INスコア", "OUTスコア", "TOTAL", "グロス順位"]]
        st.dataframe(gross_table.reset_index(drop=True), use_container_width=True)
    else:
        st.info("スコアがまだ十分に入力されていません。")

    # -----------------------------
    # ④ SNS共有エリア
    # -----------------------------
    st.subheader("SNS・メモ用 共有テキスト / 自分だけ表示")

    # 背景テーマ（実際の画像生成は別途拡張想定。ここではテーマ名のみ）
    theme = st.selectbox(
        "背景テーマ（イメージ）",
        [
            "芝生＋トロフィー（王道）",
            "単色グリーン",
            "ゴールドグラデーション",
            "ブルーグラデーション",
            "ゴルフボール＋アイアン",
            "ゴルフ場（フェアウェイ）",
            "花吹雪",
            "紅葉グラウンド",
            "ナイトグリーン",
            "白背景＋金ライン",
        ],
    )

    # タイトルスタンプ風コメント
    preset_titles = [
        "自己ベスト更新！",
        "今日のスコア結果",
        "やったぜベストスコア！",
        "勝負はオレの勝ち！",
        "Shot of the Day",
        "My Golf Record",
    ]
    st.write("スタンプ風タイトルを選ぶか、自分で入力できます。")
    col1, col2 = st.columns(2)
    with col1:
        title_choice = st.selectbox("タイトル（プリセット）", ["（選択しない）"] + preset_titles)
    with col2:
        custom_title = st.text_input("タイトル（自由入力）", value="")

    if custom_title.strip():
        mode_title = custom_title.strip()
    elif title_choice != "（選択しない）":
        mode_title = title_choice
    else:
        mode_title = "GOLF SCORE"

    st.markdown("#### 自分のスコアだけテキスト化")

    if len(gross_valid) == 0:
        st.info("まずスコアを入力してください。")
    else:
        names_for_select = list(work["名前"].fillna("").replace("", pd.NA).dropna().unique())
        if not names_for_select:
            st.info("名前が入力されていません。")
        else:
            target_name = st.selectbox("自分の名前を選択", names_for_select)
            row = work[work["名前"] == target_name].iloc[0]

            # ランキング情報をマージ
            if target_name in net_valid["名前"].values:
                net_rank_val = net_valid.loc[net_valid["名前"] == target_name, "ハンデ順位"].iloc[0]
                row["ハンデ順位"] = net_rank_val
            if target_name in gross_valid["名前"].values:
                gross_rank_val = gross_valid.loc[gross_valid["名前"] == target_name, "グロス順位"].iloc[0]
                row["グロス順位"] = gross_rank_val

            share_text = get_share_text(
                mode_title=mode_title,
                tournament_name=tournament_name,
                memo=memo,
                play_date=play_date,
                player_row=row,
            )

            st.markdown(f"**選択中の背景テーマ：** {theme}")
            st.text_area(
                "このテキストをコピーして、LINEやインスタのキャプション・メモアプリに貼り付けてください。",
                value=share_text,
                height=200,
            )

            st.caption("※ 画像背景やデザインは今後の拡張で反映可能（現状はテキスト共有用）。")
