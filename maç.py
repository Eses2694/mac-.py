import streamlit as st
import pandas as pd
import numpy as np
import glob

st.set_page_config(page_title="Pro Oyun Tarzı Maç Analizi v4", layout="centered")
st.title("⚽ Oyun Tarzı Eşleşme & Güncel Bülten Analizi (v4)")

repo_excels = glob.glob("*.xlsx") + glob.glob("*.xls")
auto_data = [f for f in repo_excels if "fixture" not in f.lower()]
auto_fixtures = [f for f in repo_excels if "fixture" in f.lower()]

with st.expander("📂 Dosya Durumu / Manuel Yükleme (Opsiyonel)", expanded=False):
    col1, col2 = st.columns(2)
    with col1:
        up_data = st.file_uploader("Ek Sezon Verisi Yükle", type=["xlsx", "xls"], accept_multiple_files=True)
    with col2:
        up_fix = st.file_uploader("Ek Fikstür Yükle", type=["xlsx", "xls"], accept_multiple_files=True)

data_files = up_data if up_data else auto_data
fixture_files = up_fix if up_fix else auto_fixtures

if auto_data or auto_fixtures:
    st.caption(f"✅ GitHub'dan otomatik yüklendi: **{len(auto_data)} Veri Dosyası**, **{len(auto_fixtures)} Fikstür Dosyası**")

@st.cache_data
def load_all_leagues(files):
    all_dfs = {}
    for file in files:
        excel = pd.ExcelFile(file)
        for sheet in excel.sheet_names:
            df = pd.read_excel(file, sheet_name=sheet)
            if 'FTHG' in df.columns and 'FTAG' in df.columns:
                df_played = df.dropna(subset=['FTHG', 'FTAG']).copy()
                if len(df_played) > 0:
                    df_played['Date_dt'] = pd.to_datetime(df_played['Date'], dayfirst=True, errors='coerce')
                    df_played = df_played.sort_values('Date_dt').reset_index(drop=True)
                    all_dfs[sheet] = df_played
    return all_dfs
def calculate_team_indices(df):
    teams = pd.unique(df[['HomeTeam', 'AwayTeam']].values.ravel('K'))
    teams = [t for t in teams if pd.notna(t)]
    stats = []
    for team in teams:
        home_games = df[df['HomeTeam'] == team]
        away_games = df[df['AwayTeam'] == team]
        total_games = len(home_games) + len(away_games)
        if total_games == 0:
            continue
        gf = home_games['FTHG'].sum() + away_games['FTAG'].sum()
        ga = home_games['FTAG'].sum() + away_games['FTHG'].sum()
        ht_gf = (home_games['HTHG'].sum() + away_games['HTAG'].sum()) if 'HTHG' in df.columns else 0
        ht_ga = (home_games['HTAG'].sum() + away_games['HTHG'].sum()) if 'HTHG' in df.columns else 0
        sh_gf = max(0, gf - ht_gf)
        sh_ga = max(0, ga - ht_ga)
        hs = home_games['HS'].sum() if 'HS' in df.columns else 0
        as_ = away_games['AS'].sum() if 'AS' in df.columns else 0
        hs_against = home_games['AS'].sum() if 'AS' in df.columns else 0
        as_against = away_games['HS'].sum() if 'HS' in df.columns else 0
        hst = home_games['HST'].sum() if 'HST' in df.columns else 0
        ast = away_games['AST'].sum() if 'AST' in df.columns else 0
        hst_against = home_games['AST'].sum() if 'AST' in df.columns else 0
        ast_against = away_games['HST'].sum() if 'HST' in df.columns else 0
        hc = home_games['HC'].sum() if 'HC' in df.columns else 0
        ac = away_games['AC'].sum() if 'AC' in df.columns else 0
        hc_against = home_games['AC'].sum() if 'AC' in df.columns else 0
        ac_against = away_games['HC'].sum() if 'HC' in df.columns else 0
        hf = home_games['HF'].sum() if 'HF' in df.columns else 0
        af = away_games['AF'].sum() if 'AF' in df.columns else 0
        hy = home_games['HY'].sum() if 'HY' in df.columns else 0
        ay = away_games['AY'].sum() if 'AY' in df.columns else 0
        
        total_shots_match = (hs + as_ + hs_against + as_against) / total_games
        total_goals_match = (gf + ga) / total_games
        shot_ratio = (hs + as_) / max(1, (hs + as_ + hs_against + as_against))
        corner_ratio = (hc + ac) / max(1, (hc + ac + hc_against + ac_against))
        aggression_raw = ((hf + af) + (hy + ay) * 3) / total_games
        corners_match = (hc + ac + hc_against + ac_against) / total_games
        vulnerability_raw = (ga * 2 + (hst_against + ast_against) * 0.5) / total_games
        clinical_raw = ((hst + ast) * 0.5 + gf * 1.5) / total_games
        first_half_raw = (ht_gf + ht_ga) / total_games
        second_half_raw = (sh_gf + sh_ga) / total_games
        chaos_raw = (abs(gf - ga) + (hy + ay) * 1.5 + total_shots_match * 0.3) / total_games
        xg_proxy_raw = ((hst + ast) * 0.35 + (hs + as_) * 0.08 + (hc + ac) * 0.12) / total_games
        lockdown_raw = 100.0 / max(0.5, total_goals_match * 2.5 + total_shots_match * 0.15)
        
        stats.append({
            'Team': team,
            'Tempo_Raw': total_shots_match * 0.6 + total_goals_match * 4,
            'Kontrol_Raw': (shot_ratio * 0.6 + corner_ratio * 0.4) * 100,
            'Sertlik_Raw': aggression_raw,
            'Korner_Raw': corners_match,
            'Kirilganlik_Raw': vulnerability_raw,
            'Bitiricilik_Raw': clinical_raw,
            'IlkYari_Raw': first_half_raw,
            'IkinciYari_Raw': second_half_raw,
            'Kaos_Raw': chaos_raw,
            'xG_Raw': xg_proxy_raw,
            'Kilit_Raw': lockdown_raw
        })
        
    stats_df = pd.DataFrame(stats)
    def normalize(col):
        if col.max() == col.min():
            return 50.0
        return round(((col - col.min()) / (col.max() - col.min())) * 100, 1)
        
    stats_df['xG Kalitesi (xG Proxy)'] = normalize(stats_df['xG_Raw'])
    stats_df['Kilit / Kısır Maç (Lockdown)'] = normalize(stats_df['Kilit_Raw'])
    stats_df['Tempo Endeksi (Pace)'] = normalize(stats_df['Tempo_Raw'])
    stats_df['Kontrol Endeksi (TCIX)'] = normalize(stats_df['Kontrol_Raw'])
    stats_df['Bitiricilik Endeksi (Clinical)'] = normalize(stats_df['Bitiricilik_Raw'])
    stats_df['İlk Yarı Hareketlilik (1H)'] = normalize(stats_df['IlkYari_Raw'])
    stats_df['İkinci Yarı Patlama (2H)'] = normalize(stats_df['IkinciYari_Raw'])
    stats_df['Kaos / Yüksek Sapma (Chaos)'] = normalize(stats_df['Kaos_Raw'])
    stats_df['Sertlik / Pres Endeksi'] = normalize(stats_df['Sertlik_Raw'])
    stats_df['Korner / Duran Top Endeksi'] = normalize(stats_df['Korner_Raw'])
    stats_df['Savunma Zafiyeti Endeksi'] = normalize(stats_df['Kirilganlik_Raw'])
    return stats_df.set_index('Team')
def get_odds_col(df):
    for c in ['B365H', 'AvgH', 'PSH', 'BWH', 'IWH']:
        if c in df.columns:
            return c, c[:-1] + 'A'
    return None, None

def get_venue_profile(df_played, team, is_home_venue, last_n=5):
    sub = df_played[df_played['HomeTeam'] == team].tail(last_n) if is_home_venue else df_played[df_played['AwayTeam'] == team].tail(last_n)
    if len(sub) == 0:
        return 0.0, 1.0
    scored = sum(1 for _, r in sub.iterrows() if (r['FTHG'] if is_home_venue else r['FTAG']) > 0)
    clean_sheet = sum(1 for _, r in sub.iterrows() if (r['FTAG'] if is_home_venue else r['FTHG']) == 0)
    return scored / len(sub), clean_sheet / len(sub)

def get_filtered_matches(df_played, indices_df, team, index_name, threshold, venue="Tümü", dynamic_mode=False, target_odds_ratio=None):
    if venue == "Sadece İç Saha":
        team_matches = df_played[df_played['HomeTeam'] == team].copy()
    elif venue == "Sadece Deplasman":
        team_matches = df_played[df_played['AwayTeam'] == team].copy()
    else:
        team_matches = df_played[(df_played['HomeTeam'] == team) | (df_played['AwayTeam'] == team)].copy()
        
    h_col, a_col = get_odds_col(df_played)
    filtered_rows = []
    for idx, row in team_matches.iterrows():
        is_home = row['HomeTeam'] == team
        opp = row['AwayTeam'] if is_home else row['HomeTeam']
        if target_odds_ratio is not None and h_col and pd.notna(row.get(h_col)) and pd.notna(row.get(a_col)):
            m_ratio = (row[h_col] / max(0.1, row[a_col])) if is_home else (row[a_col] / max(0.1, row[h_col]))
            if abs(np.log(m_ratio) - np.log(target_odds_ratio)) > 0.65:
                continue
        if dynamic_mode and pd.notna(row.get('Date_dt')):
            past_df = df_played[df_played['Date_dt'] < row['Date_dt']]
            if len(past_df) < 10:
                continue
            curr_indices = calculate_team_indices(past_df)
            if opp not in curr_indices.index:
                continue
            opp_score = curr_indices.loc[opp, index_name]
        else:
            if opp not in indices_df.index:
                continue
            opp_score = indices_df.loc[opp, index_name]
            
        if opp_score >= threshold:
            ht_g = (int(row['HTHG']) + int(row['HTAG'])) if pd.notna(row.get('HTHG')) else -1
            ht_score = f"{int(row['HTHG'])}-{int(row['HTAG'])}" if ht_g >= 0 else "-"
            ft_score = f"{int(row['FTHG'])}-{int(row['FTAG'])}"
            total_goals = int(row['FTHG']) + int(row['FTAG'])
            btts = "Yes" if (row['FTHG'] > 0 and row['FTAG'] > 0) else "No"
            over25 = "Yes" if total_goals > 2.5 else "No"
            team_g = int(row['FTHG']) if is_home else int(row['FTAG'])
            opp_g = int(row['FTAG']) if is_home else int(row['FTHG'])
            res_code = "W" if team_g > opp_g else ("D" if team_g == opp_g else "L")
            filtered_rows.append({
                'Date': str(row['Date'])[:10],
                'Match': f"{row['HomeTeam']} vs {row['AwayTeam']}",
                'Halftime': ht_score, 'Full time': ft_score,
                'Result': res_code, 'BTTS': btts, 'Over 2.5': over25,
                'Opp. Index': round(float(opp_score), 1), '_total_goals': total_goals, '_ht_goals': ht_g
            })
    return pd.DataFrame(filtered_rows)

def style_table(val):
    if val in ['Yes', 'W']:
        return 'background-color: #a8e6cf; color: black; font-weight: bold;'
    elif val in ['No', 'L']:
        return 'background-color: #ff8b94; color: black;'
    elif val == 'D':
        return 'background-color: #dcedc1; color: black; font-weight: bold;'
    elif val == '?':
        return 'background-color: #fff3cd; color: black; font-weight: bold;'
    return ''
if data_files:
    all_leagues_data = load_all_leagues(data_files)
    all_indices = {lg: calculate_team_indices(df) for lg, df in all_leagues_data.items()}
    tab1, tab2 = st.tabs(["🔥 Güncel Bülten (Maç Bazlı Özet)", "🔍 Tekil Takım Analizi"])
    
    with tab1:
        if fixture_files:
            fix_list = []
            for f in fixture_files:
                xls = pd.ExcelFile(f)
                for sh in xls.sheet_names:
                    fdf = pd.read_excel(f, sheet_name=sh)
                    if 'HomeTeam' in fdf.columns and 'AwayTeam' in fdf.columns:
                        if 'Div' not in fdf.columns:
                            fdf['Div'] = sh
                        fix_list.append(fdf)
            if fix_list:
                fixtures_df = pd.concat(fix_list, ignore_index=True).dropna(subset=['HomeTeam', 'AwayTeam'])
                fixtures_df['Date_Str'] = pd.to_datetime(fixtures_df['Date'], dayfirst=True, errors='coerce').dt.strftime('%Y-%m-%d').fillna(fixtures_df['Date'].astype(str).str[:10])
                
                avail_dates = sorted(fixtures_df['Date_Str'].unique().tolist())
                selected_dates = st.multiselect("📅 Tarih Filtresi (İstediğin günleri seç):", avail_dates, default=avail_dates)
                if selected_dates:
                    fixtures_df = fixtures_df[fixtures_df['Date_Str'].isin(selected_dates)]
                
                index_options = [
                    'xG Kalitesi (xG Proxy)', 'Kilit / Kısır Maç (Lockdown)',
                    'Tempo Endeksi (Pace)', 'Kontrol Endeksi (TCIX)', 'Bitiricilik Endeksi (Clinical)',
                    'İlk Yarı Hareketlilik (1H)', 'İkinci Yarı Patlama (2H)', 'Kaos / Yüksek Sapma (Chaos)',
                    'Sertlik / Pres Endeksi', 'Korner / Duran Top Endeksi', 'Savunma Zafiyeti Endeksi'
                ]
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    selected_scan_idx = st.selectbox("Oyun Tarzı", ["Tümü (11 Endeks)"] + index_options)
                with c2:
                    scan_threshold = st.slider("Tarz Eşiği", 60, 95, 75, key="scan_th")
                with c3:
                    min_matches = st.slider("Min. Maç", 3, 10, 4, key="min_m")
                with c4:
                    min_win_rate = st.slider("Min. Oran (%)", 65, 100, 80, key="min_wr")
                
                p1, p2, p3, p4 = st.columns(4)
                with p1:
                    use_home_away = st.checkbox("🏟️ İç/Dış Saha", value=True)
                with p2:
                    use_double_confirm = st.checkbox("🤝 Çift Onay", value=False)
                with p3:
                    use_odds_filter = st.checkbox("⚖️ Güç Dengesi", value=True)
                with p4:
                    use_dynamic_scan = st.checkbox("⏳ Dinamik Puan", value=False)
                
                target_indices = index_options if selected_scan_idx == "Tümü (11 Endeks)" else [selected_scan_idx]
                raw_signals = []
                for _, row in fixtures_df.iterrows():
                    div = str(row.get('Div', '')).strip()
                    home = str(row['HomeTeam']).strip()
                    away = str(row['AwayTeam']).strip()
                    m_date = row['Date_Str']
                    target_div = div if div in all_leagues_data else None
                    if not target_div:
                        for lg_key, idx_df in all_indices.items():
                            if home in idx_df.index and away in idx_df.index:
                                target_div = lg_key
                                break
                    if target_div and home in all_indices[target_div].index and away in all_indices[target_div].index:
                        df_lg = all_leagues_data[target_div]
                        idx_lg = all_indices[target_div]
                        fh_col, fa_col = get_odds_col(fixtures_df)
                        f_ratio = None
                        heavy_favorite = False
                        if fh_col and pd.notna(row.get(fh_col)) and pd.notna(row.get(fa_col)):
                            h_odd, a_odd = float(row[fh_col]), float(row[fa_col])
                            if h_odd < 1.55 or a_odd < 1.55:
                                heavy_favorite = True
                            if use_odds_filter:
                                f_ratio = h_odd / max(0.1, a_odd)
                        
                        h_sc, h_cs = get_venue_profile(df_lg, home, True, 5)
                        a_sc, a_cs = get_venue_profile(df_lg, away, False, 5)
                        is_locked_match = (idx_lg.loc[home, 'Kilit / Kısır Maç (Lockdown)'] >= 72 or idx_lg.loc[away, 'Kilit / Kısır Maç (Lockdown)'] >= 72)
                        both_can_score = (h_sc >= 0.60 and a_sc >= 0.60 and h_cs <= 0.40 and a_cs <= 0.40 and not heavy_favorite and not is_locked_match)
                        
                        match_signals = []
                        for analyzed_team, opp_team, v_mode in [(home, away, "Sadece İç Saha"), (away, home, "Sadece Deplasman")]:
                            active_venue = v_mode if use_home_away else "Tümü"
                            is_h = (analyzed_team == home)
                            t_ratio = f_ratio if (f_ratio and is_h) else ((1.0 / f_ratio) if f_ratio else None)
                            for idx_name in target_indices:
                                opp_val = idx_lg.loc[opp_team, idx_name]
                                if opp_val >= scan_threshold:
                                    res = get_filtered_matches(df_lg, idx_lg, analyzed_team, idx_name, scan_threshold, active_venue, use_dynamic_scan, t_ratio)
                                    tot = len(res)
                                    if tot >= min_matches:
                                        btts_yes = (res['BTTS'] == 'Yes').sum()
                                        btts_no = (res['BTTS'] == 'No').sum()
                                        o25_yes = (res['Over 2.5'] == 'Yes').sum()
                                        u25_yes = (res['Over 2.5'] == 'No').sum()
                                        ht_valid = res[res['_ht_goals'] >= 0]
                                        ht05_yes = (ht_valid['_ht_goals'] > 0).sum() if len(ht_valid) > 0 else 0
                                        wins = (res['Result'] == 'W').sum()
                                        draws = (res['Result'] == 'D').sum()
                                        losses = (res['Result'] == 'L').sum()
                                        unbeaten = wins + draws
                                        avg_g = round(res['_total_goals'].mean(), 2)
                                        win_lbl = "MS 1" if is_h else "MS 2"
                                        unb_lbl = "1X" if is_h else "X2"
                                        los_lbl = "MS 2" if is_h else "MS 1"
                                        checks = [
                                            (win_lbl, wins, round((wins / tot) * 100), True),
                                            (unb_lbl, unbeaten, round((unbeaten / tot) * 100), False),
                                            (los_lbl, losses, round((losses / tot) * 100), True),
                                            ('KG Var', btts_yes, round((btts_yes / tot) * 100), use_double_confirm),
                                            ('KG Yok', btts_no, round((btts_no / tot) * 100), use_double_confirm),
                                            ('2.5 Üst', o25_yes, round((o25_yes / tot) * 100), use_double_confirm),
                                            ('2.5 Alt', u25_yes, round((u25_yes / tot) * 100), use_double_confirm)
                                        ]
                                        if len(ht_valid) >= min_matches:
                                            checks.append(('İY 0.5 Üst', ht05_yes, round((ht05_yes / len(ht_valid)) * 100), False))
                                        for label_t, count_t, pct_t, req_double in checks:
                                            if pct_t < min_win_rate:
                                                continue
                                            if label_t == 'KG Var' and not both_can_score:
                                                continue
                                            if label_t in ['2.5 Üst', 'İY 0.5 Üst'] and is_locked_match:
                                                continue
                                            conf_score = min(100, round(pct_t * 0.7 + min(tot, 8) * 3.5))
                                            match_signals.append({
                                                'Lig': target_div, 'Tarih': m_date, 'Maç': f"{home} vs {away}",
                                                'Odak': f"{analyzed_team} ({'Ev' if is_h else 'Dep'})",
                                                'Tarz': idx_name.split(' ')[0], 'Puan': round(opp_val, 1),
                                                'Tercih': label_t, 'Seri': f"{count_t}/{tot} (%{pct_t})",
                                                'Ort. Gol': avg_g, 'Güven': conf_score,
                                                '_div': target_div, '_team': analyzed_team, '_opp': opp_team,
                                                '_idx': idx_name, '_venue': active_venue, '_req_double': req_double, '_ratio': t_ratio
                                            })
                        for s in match_signals:
                            same_pref_teams = set(x['Odak'] for x in match_signals if x['Tercih'] == s['Tercih'])
                            if len(same_pref_teams) >= 2:
                                s['Güven'] = min(100, s['Güven'] + 10)
                            if s['_req_double'] and len(same_pref_teams) < 2:
                                continue
                            raw_signals.append(s)
                if raw_signals:
                    sig_df = pd.DataFrame(raw_signals).sort_values(by='Güven', ascending=False)
                    grouped_rows = []
                    for (lg, dt, mt, pref), grp in sig_df.groupby(['Lig', 'Tarih', 'Maç', 'Tercih'], sort=False):
                        best = grp.iloc[0]
                        styles_str = " + ".join(grp['Tarz'].unique())
                        grouped_rows.append({
                            'Lig': lg, 'Tarih': dt, 'Maç': mt,
                            'En Güçlü Tercih': pref, 'Güven': best['Güven'],
                            'En İyi Seri': f"{best['Odak']}: {best['Seri']}",
                            'Destekleyen Tarzlar': styles_str, 'Ort. Gol': best['Ort. Gol']
                        })
                    
                    final_df = pd.DataFrame(grouped_rows).sort_values(by='Güven', ascending=False).drop_duplicates(subset=['Maç'])
                    st.success(f"Bültende yüksek güvenli **{len(final_df)} adet** tekil maç fırsatı bulundu!")
                    st.dataframe(final_df, use_container_width=True, hide_index=True)
                    
                    st.markdown("---")
                    st.subheader("📋 Seçilen Maçın Detaylı Tablosu")
                    selected_match = st.selectbox("İncelemek istediğiniz maçı seçin:", final_df['Maç'].tolist())
                    match_sub = sig_df[sig_df['Maç'] == selected_match]
                    
                    sub_labels = [f"{r['Odak']} | {r['Tarz']} Endeksi -> {r['Tercih']} ({r['Seri']})" for _, r in match_sub.iterrows()]
                    sel_sub_label = st.selectbox("Bu maça ait hangi alt analizi görmek istersiniz?", sub_labels)
                    sel_row = match_sub.iloc[sub_labels.index(sel_sub_label)]
                    
                    det_df = get_filtered_matches(all_leagues_data[sel_row['_div']], all_indices[sel_row['_div']], sel_row['_team'], sel_row['_idx'], scan_threshold, sel_row['_venue'], use_dynamic_scan, sel_row['_ratio'])
                    next_row = pd.DataFrame([{
                        'Date': sel_row['Tarih'], 'Match': sel_row['Maç'],
                        'Halftime': '?', 'Full time': '?', 'Result': '?', 'BTTS': '?', 'Over 2.5': '?',
                        'Opp. Index': sel_row['Puan'], '_total_goals': 0, '_ht_goals': -1
                    }])
                    det_df = pd.concat([det_df, next_row], ignore_index=True).drop(columns=['_total_goals', '_ht_goals'])
                    st.dataframe(
                        det_df.style.map(style_table, subset=['Result', 'BTTS', 'Over 2.5', 'Halftime', 'Full time'])
                        .format({'Opp. Index': '{:.1f}'})
                        .background_gradient(subset=['Opp. Index'], cmap='YlGnBu'),
                        use_container_width=True, hide_index=True
                    )
                else:
                    st.warning("Bu filtrelerle eşleşen maç bulunamadı. Kaydırıcılardan eşik veya min. maç sayısını biraz düşürebilirsin.")
        else:
            st.info("👈 Yukarıdaki menüden fikstür dosyanı yükle veya GitHub klasörüne `fixtures.xlsx` ekle.")
    with tab2:
        st.header("🔍 Tekil Takım ve Lig Analizi")
        tc1, tc2, tc3, tc4, tc5 = st.columns(5)
        with tc1:
            selected_league = st.selectbox("1. Lig Seçin", list(all_leagues_data.keys()), key="t2_lg")
        df_played = all_leagues_data[selected_league]
        indices_df = all_indices[selected_league]
        teams_list = sorted(indices_df.index.tolist())
        with tc2:
            selected_team = st.selectbox("2. Analiz Edilecek Takım", teams_list, key="t2_tm")
        with tc3:
            selected_index = st.selectbox("3. Rakip Oyun Tarzı", [
                'xG Kalitesi (xG Proxy)', 'Kilit / Kısır Maç (Lockdown)',
                'Tempo Endeksi (Pace)', 'Kontrol Endeksi (TCIX)', 'Bitiricilik Endeksi (Clinical)',
                'İlk Yarı Hareketlilik (1H)', 'İkinci Yarı Patlama (2H)', 'Kaos / Yüksek Sapma (Chaos)',
                'Sertlik / Pres Endeksi', 'Korner / Duran Top Endeksi', 'Savunma Zafiyeti Endeksi'
            ], key="t2_idx")
        with tc4:
            threshold = st.slider("4. Min. Endeks Eşiği", 50, 95, 75, key="t2_th")
        with tc5:
            upcoming_opp = st.selectbox("5. Sıradaki Rakip", ["Yok"] + [t for t in teams_list if t != selected_team], key="t2_opp")
            
        opt1, opt2 = st.columns(2)
        with opt1:
            t2_venue = st.radio("Saha Filtresi:", ["Tümü", "Sadece İç Saha", "Sadece Deplasman"], horizontal=True)
        with opt2:
            t2_dyn = st.checkbox("⏳ Maç Günü Dinamik Puanlama Kullan", value=False, key="t2_dyn")
        
        res_df = get_filtered_matches(df_played, indices_df, selected_team, selected_index, threshold, t2_venue, t2_dyn)
        if len(res_df) > 0:
            avg_goals = round(res_df['_total_goals'].mean(), 2)
            btts_count = (res_df['BTTS'] == 'Yes').sum()
            over25_count = (res_df['Over 2.5'] == 'Yes').sum()
            win_count = (res_df['Result'] == 'W').sum()
            draw_count = (res_df['Result'] == 'D').sum()
            loss_count = (res_df['Result'] == 'L').sum()
            total_m = len(res_df)
            
            st.subheader(f"📊 {selected_team} vs Yüksek {selected_index} Takımları ({t2_venue})")
            st.info(f"**Özet:** {selected_team}, **{selected_index}** değeri **{threshold}+** olan rakiplere karşı **{total_m} maçta**: **{win_count}G - {draw_count}B - {loss_count}M** | **Ort. Gol:** {avg_goals} | **KG Var:** {btts_count}/{total_m} | **2.5 Üst:** {over25_count}/{total_m}")
            
            if upcoming_opp != "Yok":
                opp_next_score = indices_df.loc[upcoming_opp, selected_index]
                next_row = pd.DataFrame([{
                    'Date': 'Sıradaki Maç', 'Match': f"{selected_team} vs {upcoming_opp}",
                    'Halftime': '?', 'Full time': '?', 'Result': '?', 'BTTS': '?', 'Over 2.5': '?',
                    'Opp. Index': round(float(opp_next_score), 1), '_total_goals': 0, '_ht_goals': -1
                }])
                res_df = pd.concat([res_df, next_row], ignore_index=True)
            display_df = res_df.drop(columns=['_total_goals', '_ht_goals'])
            st.dataframe(
                display_df.style.map(style_table, subset=['Result', 'BTTS', 'Over 2.5', 'Halftime', 'Full time'])
                .format({'Opp. Index': '{:.1f}'})
                .background_gradient(subset=['Opp. Index'], cmap='YlGnBu'),
                use_container_width=True, hide_index=True
            )
            with st.expander("📋 Ligdeki Tüm Takımların Oyun Tarzı Puanlarını Gör"):
                st.dataframe(indices_df.sort_values(by=selected_index, ascending=False), use_container_width=True)
        else:
            st.warning(f"{selected_team} takımının seçilen kriterlere uygun oynadığı maç bulunamadı.")
