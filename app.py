import streamlit as st
import pandas as pd
from datetime import date

st.set_page_config(page_title="ゴルフ集計 Lite", page_icon="⛳", layout="centered")

# --------------------------
# セッション初期化
# --------------------------
def init_state():
    ss = st.session_state
    ss.setdefault("stage", "CONFIG")  # CONFIG -> MEMBERS -> HANDICAP -> SCORES -> RESULT
    ss.setdefault("mode", "ハンデなし")
    ss.setdefault("n_players", 8)
    ss.setdefault("tournament_name", "")
    ss.setdefault("memo", "")
    ss.setdefault("play_date", date.today())
    ss.setdefault("players_df", None)    # 名前・チーム
    ss.setdefault("handicap_df", None)   # ハンデ
    ss.setdefault("score_df", None)      # スコア
    ss.setdefault("history", [])         # 大会履歴（アプリ起動中のみ）

init_state()


# --------------------------
# 共通：個人＋チーム集計
# --------------------------
def calc_results(players_df, handicap_df, score_df):
    df = players_df.merge(handicap_df, on="名前", how="left").merge(score_df, on="名前", how="left")

    for col in ["INスコア", "OUTスコア", "INハンデ", "OUTハンデ"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["TOTAL"] = df["INスコア"] + df["OUTスコア"]
    df["ハンデ計"] = df["INハンデ"] + df["OUTハンデ"]
    df["NET"] = df["TOTAL"] - df["ハンデ計"]

    valid_total = df[df["TOTAL"] > 0].copy()
    if not valid_total.empty:
        valid_total["グロス順位"] = valid_total["TOTAL"].rank(method="min", ascending=True)
    else:
        valid_total["グロス順位"] = pd.NA

    valid_net = df[df["TOTAL"] > 0].copy()
    if not valid_net.empty:
        valid_net["NET順位"] = valid_net["NET"].rank(method="min", ascending=True)
    else:
        valid_net["NET順位"] = pd.NA

    df = df.merge(valid_total[["名前", "グロス順位"]], on="名前", how="left") \
           .merge(valid_net[["名前", "NET順位"]], on="名前", how="left")

    # チーム集計（NET合計）
    team_df = None
    if "チーム" in df.columns:
        tmp = df.groupby("チーム", dropna=True).agg(
            NET合計=("NET", "sum"),
            メンバー数=("名前", "count"),
        ).reset_index()
        if not tmp.empty:
            tmp["チーム順位"] = tmp["NET合計"].rank(method="min", ascending=True)
            team_df = tmp

    return df, team_df


# --------------------------
# CONFIG 画面
# --------------------------
def screen_config():
    st.title("⛳ ゴルフ集計 Lite")

    st.subheader("大会設定")

    col1, col2 = st.columns(2)
    with col1:
        st.session_state.tournament_name = st.text_input("大会名（任意）", st.session_state.tournament_name)
        st.session_state.memo = st.text_area("メモ（ゴルフ場名・天気・一言など）", st.session_state.memo, height=80)
    with col2:
        st.session_state.play_date = st.date_input("日付", st.session_state.play_date)

        # 人数：スライダー＋数値入力両方
        st.write("参加人数")
        col_n1, col_n2 = st.columns([3, 2])
        with col_n1:
            n_slider = st.slider("人数（スライダー）", 1, 100, st.session_state.n_players, label_visibility="collapsed")
        with col_n2:
            n_input = st.number_input("人数（ボタンで調整）", min_value=1, max_value=100,
                                      value=st.session_state.n_players, step=1)

        # どちらか動いた方を優先
        if n_slider != st.session_state.n_players:
            st.session_state.n_players = int(n_slider)
        elif n_input != st.session_state.n_players:
            st.session_state.n_players = int(n_input)

        st.session_state.mode = st.radio("方式", ["ハンデなし", "ハンデあり"], index=0 if st.session_state.mode == "ハンデなし" else 1)

    st.markdown("---")

    if st.button("メンバー入力へ ▶"):
        # メンバー表を初期化
        n = st.session_state.n_players
        st.session_state.players_df = pd.DataFrame({
            "名前": [f"Player{i+1}" for i in range(n)],
            "チーム": ["" for _ in range(n)],
        })
        # ハンデ・スコアも初期化
        st.session_state.handicap_df = pd.DataFrame({
            "名前": st.session_state.players_df["名前"],
            "INハンデ": [0] * n,
            "OUTハンデ": [0] * n,
        })
        st.session_state.score_df = pd.DataFrame({
            "名前": st.session_state.players_df["名前"],
            "INスコア": [0] * n,
            "OUTスコア": [0] * n,
        })
        st.session_state.stage = "MEMBERS"
        st.experimental_rerun()


# --------------------------
# MEMBERS 画面
# --------------------------
def screen_members():
    st.header("メンバー・チーム入力")

    st.caption("※ 名前とチーム名を入力（チーム戦不要ならチーム列は空白のままでOK）")
    df = st.session_state.players_df.copy()

    edited = st.data_editor(
        df,
        num_rows="fixed",
        use_container_width=True,
        key="members_editor",
    )
    st.session_state.players_df = edited

    col_back, col_next = st.columns(2)
    if col_back.button("◀ 設定に戻る"):
        st.session_state.stage = "CONFIG"
        st.experimental_rerun()

    if col_next.button("ハンデ入力へ ▶" if st.session_state.mode == "ハンデあり" else "スコア入力へ ▶"):
        # 名前変更をハンデ・スコア側にも反映
        names = edited["名前"].tolist()
        st.session_state.handicap_df["名前"] = names
        st.session_state.score_df["名前"] = names
        if st.session_state.mode == "ハンデあり":
            st.session_state.stage = "HANDICAP"
        else:
            st.session_state.stage = "SCORES"
        st.experimental_rerun()


# --------------------------
# HANDICAP 画面
# --------------------------
def screen_handicap():
    st.header("ハンデ入力（縦方向）")

    st.caption("※ 各プレイヤーの IN / OUT ハンデを入力（不要なら 0 のままでOK）")
    df = st.session_state.handicap_df.copy()

    edited = st.data_editor(
        df,
        num_rows="fixed",
        use_container_width=True,
        key="handicap_editor",
    )
    st.session_state.handicap_df = edited

    col_back, col_next = st.columns(2)
    if col_back.button("◀ メンバーに戻る"):
        st.session_state.stage = "MEMBERS"
        st.experimental_rerun()

    if col_next.button("スコア入力へ ▶"):
        st.session_state.stage = "SCORES"
        st.experimental_rerun()


# --------------------------
# SCORES 画面
# --------------------------
def screen_scores():
    st.header("スコア入力")

    st.caption("※ 各プレイヤーの IN / OUT スコアを入力して、下のボタンから結果発表へ進みます。")
    df = st.session_state.score_df.copy()

    edited = st.data_editor(
        df,
        num_rows="fixed",
        use_container_width=True,
        key="score_editor",
    )
    st.session_state.score_df = edited

    col_back, col_next = st.columns(2)
    if col_back.button("◀ " + ("ハンデ入力に戻る" if st.session_state.mode == "ハンデあり" else "メンバーに戻る")):
        st.session_state.stage = "HANDICAP" if st.session_state.mode == "ハンデあり" else "MEMBERS"
        st.experimental_rerun()

    if col_next.button("結果発表 ▶"):
        st.session_state.stage = "RESULT"
        st.experimental_rerun()


# --------------------------
# RESULT 画面
# --------------------------
def screen_result():
    st.header("結果発表")

    players_df = st.session_state.players_df
    handicap_df = st.session_state.handicap_df
    score_df = st.session_state.score_df

    full_df, team_df = calc_results(players_df, handicap_df, score_df)

    # 個人戦 NET
    st.subheader("個人戦（NET 順位）")
    net_valid = full_df[full_df["TOTAL"] > 0].dropna(subset=["NET順位"])
    if net_valid.empty:
        st.info("スコアが未入力のため、まだ順位を出せません。")
    else:
        net_show = net_valid.sort_values(["NET順位", "NET", "TOTAL"])
        st.dataframe(
            net_show[["名前", "チーム", "INスコア", "OUTスコア", "INハンデ", "OUTハンデ", "TOTAL", "NET", "NET順位"]],
            use_container_width=True,
        )

    # 個人戦 グロス
    st.subheader("個人戦（グロス TOTAL 順位）")
    gross_valid = full_df[full_df["TOTAL"] > 0].dropna(subset=["グロス順位"])
    if not gross_valid.empty:
        gross_show = gross_valid.sort_values(["グロス順位", "TOTAL"])
        st.dataframe(
            gross_show[["名前", "チーム", "INスコア", "OUTスコア", "TOTAL", "グロス順位"]],
            use_container_width=True,
        )

    # チーム戦
    st.subheader("チーム戦（NET 合計 順）")
    if team_df is None or team_df.empty:
        st.caption("※ チーム名が入力されていないか、NETが未計算です。")
    else:
        team_show = team_df.sort_values(["チーム順位", "NET合計"])
        st.dataframe(team_show, use_container_width=True)

    st.markdown("---")
    # 大会履歴に保存（アプリ起動中のみ）
    if st.button("この大会を履歴に追加"):
        st.session_state.history.append({
            "tournament_name": st.session_state.tournament_name,
            "memo": st.session_state.memo,
            "play_date": str(st.session_state.play_date),
            "players_df": players_df.to_dict(orient="list"),
            "handicap_df": handicap_df.to_dict(orient="list"),
            "score_df": score_df.to_dict(orient="list"),
        })
        st.success("履歴に追加しました（※アプリを閉じると消えます）。")

    # テキスト共有エリア
    st.subheader("テキスト共有用（コピーしてLINE・メモへ）")

    lines = []
    if st.session_state.tournament_name:
        lines.append(f"🏆 {st.session_state.tournament_name}")
    lines.append(f"📅 {st.session_state.play_date.strftime('%Y/%m/%d')}")
    if st.session_state.memo:
        lines.append(f"📝 {st.session_state.memo}")
    lines.append("")

    if not net_valid.empty:
        lines.append("【個人戦（NET）】")
        for _, row in net_show.iterrows():
            lines.append(
                f"{int(row['NET順位'])}位 {row['名前']}  NET: {int(row['NET'])}  TOTAL: {int(row['TOTAL'])}"
            )
        lines.append("")

    if team_df is not None and not team_df.empty:
        lines.append("【チーム戦（NET合計）】")
        for _, row in team_show.iterrows():
            lines.append(
                f"{int(row['チーム順位'])}位 {row['チーム']}  NET合計: {int(row['NET合計'])}（{int(row['メンバー数'])}人）"
            )
        lines.append("")

    share_text = "\n".join(lines)
    st.text_area("この内容をコピーして共有してください。", value=share_text, height=200)

    st.markdown("---")
    col_back, col_reset = st.columns(2)
    if col_back.button("◀ スコア入力に戻る"):
        st.session_state.stage = "SCORES"
        st.experimental_rerun()
    if col_reset.button("新しい大会を始める 🔁"):
        # ほぼ全リセット（履歴だけ残す）
        keep_history = st.session_state.history
        st.session_state.clear()
        st.session_state.history = keep_history
        init_state()
        st.experimental_rerun()


# --------------------------
# 画面遷移
# --------------------------
stage = st.session_state.stage

if stage == "CONFIG":
    screen_config()
elif stage == "MEMBERS":
    screen_members()
elif stage == "HANDICAP":
    screen_handicap()
elif stage == "SCORES":
    screen_scores()
elif stage == "RESULT":
    screen_result()
else:
    st.session_state.stage = "CONFIG"
    screen_config()
