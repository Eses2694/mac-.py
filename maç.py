import streamlit as st
import pandas as pd
import numpy as np
import glob

st.set_page_config(page_title="Endeks Laboratuvarı & Maç Analizi", layout="centered")
st.title("⚽ Oyun Tarzı Endeks Laboratuvarı & Analiz (Pro)")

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
    h_odds_col = next((c for c in ['B365H', 'AvgH', 'PSH', 'BWH'] if c in df.columns), None)
    a_odds_col = h_odds_col[:-1] + 'A' if h_odds_col else None
    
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
        sh_gf, sh_ga = max(0, gf - ht_gf), max(0, ga - ht_ga)
        
        hs = home_games['HS'].sum() if 'HS' in df.columns else 0
        as_ = away_games['AS'].sum() if 'AS' in df.columns else 0
        hs_ag = home_games['AS'].sum() if 'AS' in df.columns else 0
        as_ag = away_games['HS'].sum() if 'HS' in df.columns else 0
        hst = home_games['HST'].sum() if 'HST' in df.columns else 0
        ast = away_games['AST'].sum() if 'AST' in df.columns else 0
        hst_ag = home_games['AST'].sum() if 'AST' in df.columns else 0
        ast_ag = away_games['HST'].sum() if 'HST' in df.columns else 0
        hc = home_games['HC'].sum() if 'HC' in df.columns else 0
        ac = away_games['AC'].sum() if 'AC' in df.columns else 0
        hc_ag = home_games['AC'].sum() if 'AC' in df.columns else 0
        ac_ag = away_games['HC'].sum() if 'HC' in df.columns else 0
        
        tot_s = (hs + as_ + hs_ag + as_ag) / total_games
        tot_sot = (hst + ast + hst_ag + ast_ag) / total_games
        tot_g = (gf + ga) / total_games
        shot_dom = (hs + as_) / max(1, (hs + as_ + hs_ag + as_ag))
        sot_dom = (hst + ast) / max(1, (hst + ast + hst_ag + ast_ag))
        corner_dom = (hc + ac) / max(1, (hc + ac + hc_ag + ac_ag))
        
        # 3 Yeni İleri Seviye Endeks Hesaplaması
        shot_quality = ((hst + ast) / max(1, (hs + as_))) * 100
        
        all_t = df[(df['HomeTeam'] == team) | (df['AwayTeam'] == team)].tail(5)
        rec_sot = sum((r['HST'] if r['HomeTeam']==team else r['AST']) for _, r in all_t.iterrows()) / max(1, len(all_t)) if 'HST' in df.columns else 0
        rec_g = sum((r['FTHG'] if r['HomeTeam']==team else r['FTAG']) for _, r in all_t.iterrows()) / max(1, len(all_t))
        momentum_raw = (rec_sot * 0.6 + rec_g * 2.0) - ((hst + ast) / total_games * 0.4 + (gf / total_games) * 1.2)
        
        odds_val_raw = 0.0
        if h_odds_col and a_odds_col:
            h_imp = (1.0 / home_games[h_odds_col].replace(0, np.nan)).mean() if len(home_games) > 0 else 0.4
            a_imp = (1.0 / away_games[a_odds_col].replace(0, np.nan)).mean() if len(away_games) > 0 else 0.4
            avg_imp = np.nanmean([h_imp, a_imp]) if not np.isnan([h_imp, a_imp]).all() else 0.4
            odds_val_raw = (sot_dom * 100) - (avg_imp * 100)
            
        stats.append({
            'Team': team,
            'Control_Raw': (shot_dom * 0.45 + sot_dom * 0.35 + corner_dom * 0.20) * 100,
            'xG_Raw': ((hst + ast) * 0.4 + (hc + ac) * 0.15 + gf * 0.8) / total_games,
            'ShotQ_Raw': shot_quality,
            'Mom_Raw': momentum_raw,
            'OddsV_Raw': odds_val_raw,
            'Pace_Raw': tot_s * 0.45 + tot_sot * 0.9 + tot_g * 3.5,
            'Leak_Raw': ((hst_ag + ast_ag) * 0.4 + ga * 1.5) / total_games,
            'H1_Raw': (ht_gf + ht_ga) / total_games,
            'H2_Raw': (sh_gf + sh_ga) / total_games,
            'Lock_Raw': 100.0 / max(0.5, tot_g * 2.5 + tot_sot * 0.4),
            'Dom_Raw': ((gf - ga) * 2 + (hst + ast - hst_ag - ast_ag) * 0.5) / total_games
        })
        
    stats_df = pd.DataFrame(stats)
    def normalize(col):
        if col.max() == col.min():
            return 50.0
        return round(((col - col.min()) / (col.max() - col.min())) * 100, 1)
        
    stats_df['1. Kontrol Endeksi (Şampiyon)'] = normalize(stats_df['Control_Raw'])
    stats_df['2. xG Hücum Baskısı (Şampiyon)'] = normalize(stats_df['xG_Raw'])
    stats_df['3. Şut Kalitesi / İsabet (Yeni)'] = normalize(stats_df['ShotQ_Raw'])
    stats_df['4. Son 5 Maç Form İvmesi (Yeni)'] = normalize(stats_df['Mom_Raw'])
    stats_df['5. Oran Sapması / Değer (Yeni)'] = normalize(stats_df['OddsV_Raw'])
    stats_df['6. İlk Yarı Hareketlilik'] = normalize(stats_df['H1_Raw'])
    stats_df['7. İkinci Yarı Patlama'] = normalize(stats_df['H2_Raw'])
    stats_df['8. Kilit / Kısır Maç'] = normalize(stats_df['Lock_Raw'])
    stats_df['9. Tempo Endeksi (Pace)'] = normalize(stats_df['Pace_Raw'])
    stats_df['10. Savunma Zaafiyeti'] = normalize(stats_df['Leak_Raw'])
    stats_df['11. Baskın Güç Farkı'] = normalize(stats_df['Dom_Raw'])
    return stats_df.set_index('Team')
INDEX_COLS = [
    '1. Kontrol Endeksi (Şampiyon)', '2. xG Hücum Baskısı (Şampiyon)',
    '3. Şut Kalitesi / İsabet (Yeni)', '4. Son 5 Maç Form İvmesi (Yeni)',
    '5. Oran Sapması / Değer (Yeni)', '6. İlk Yarı Hareketlilik',
    '7. İkinci Yarı Patlama', '8. Kilit / Kısır Maç',
    '9. Tempo Endeksi (Pace)', '10. Savunma Zaafiyeti', '11. Baskın Güç Farkı'
]

CHAMPION_COLS = [
    '1. Kontrol Endeksi (Şampiyon)', '2. xG Hücum Baskısı (Şampiyon)',
    '3. Şut Kalitesi / İsabet (Yeni)', '4. Son 5 Maç Form İvmesi (Yeni)',
    '5. Oran Sapması / Değer (Yeni)'
]

def get_filtered_matches(df_played, indices_df, team, index_name, threshold, venue="Tümü"):
    if venue == "Sadece İç Saha":
        team_matches = df_played[df_played['HomeTeam'] == team].copy()
    elif venue == "Sadece Deplasman":
        team_matches = df_played[df_played['AwayTeam'] == team].copy()
    else:
        team_matches = df_played[(df_played['HomeTeam'] == team) | (df_played['AwayTeam'] == team)].copy()
        
    filtered_rows = []
    for _, row in team_matches.iterrows():
        is_home = row['HomeTeam'] == team
        opp = row['AwayTeam'] if is_home else row['HomeTeam']
        if opp not in indices_df.index:
            continue
        opp_score = float(indices_df.loc[opp, index_name])
        if opp_score >= threshold:
            ht_score = f"{int(row['HTHG'])}-{int(row['HTAG'])}" if pd.notna(row.get('HTHG')) else "-"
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
                'Opp. Index': round(opp_score, 1), '_total_goals': total_goals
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
    tab1, tab2, tab3 = st.tabs(["🔥 Güncel Bülten (Şampiyon Filtre)", "🏆 2026-2027 Arşiv Backtest", "🔍 Tekil Takım Analizi"])
    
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
                selected_dates = st.multiselect("📅 Tarih Filtresi:", avail_dates, default=avail_dates)
                if selected_dates:
                    fixtures_df = fixtures_df[fixtures_df['Date_Str'].isin(selected_dates)]
                
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    scan_style = st.selectbox("Endeks Grubu", ["🏆 Şampiyonlar (İlk 5 Endeks)", "Tümü (11 Endeks)"] + INDEX_COLS)
                with c2:
                    scan_threshold = st.slider("Rakip Puan Eşiği", 65, 95, 75, key="s_th")
                with c3:
                    min_matches = st.slider("Min. Maç Sayısı", 4, 10, 5, key="s_mm")
                with c4:
                    min_win_rate = st.slider("Min. Tutma (%)", 75, 100, 85, key="s_wr")
                
                venue_opt = st.radio("Analiz Kapsamı:", ["Tüm Maçlar (İç + Dış)", "Sadece İç Saha / Dış Saha Ayrı"], horizontal=True)
                if scan_style == "🏆 Şampiyonlar (İlk 5 Endeks)":
                    target_styles = CHAMPION_COLS
                elif scan_style == "Tümü (11 Endeks)":
                    target_styles = INDEX_COLS
                else:
                    target_styles = [scan_style]
                opportunities = []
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
                        for analyzed_team, opp_team, v_mode in [(home, away, "Sadece İç Saha"), (away, home, "Sadece Deplasman")]:
                            active_venue = v_mode if venue_opt == "Sadece İç Saha / Dış Saha Ayrı" else "Tümü"
                            is_h = (analyzed_team == home)
                            for idx_name in target_styles:
                                opp_val = float(idx_lg.loc[opp_team, idx_name])
                                if opp_val >= scan_threshold:
                                    res = get_filtered_matches(df_lg, idx_lg, analyzed_team, idx_name, scan_threshold, active_venue)
                                    tot = len(res)
                                    if tot >= min_matches:
                                        btts_yes = (res['BTTS'] == 'Yes').sum()
                                        btts_no = (res['BTTS'] == 'No').sum()
                                        o25_yes = (res['Over 2.5'] == 'Yes').sum()
                                        u25_yes = (res['Over 2.5'] == 'No').sum()
                                        wins = (res['Result'] == 'W').sum()
                                        unbeaten = wins + (res['Result'] == 'D').sum()
                                        avg_g = round(res['_total_goals'].mean(), 2)
                                        win_lbl = "MS 1" if is_h else "MS 2"
                                        unb_lbl = "1X" if is_h else "X2"
                                        checks = [
                                            ('2.5 Üst', o25_yes, round((o25_yes / tot) * 100)),
                                            ('2.5 Alt', u25_yes, round((u25_yes / tot) * 100)),
                                            ('KG Var', btts_yes, round((btts_yes / tot) * 100)),
                                            ('KG Yok', btts_no, round((btts_no / tot) * 100)),
                                            (win_lbl, wins, round((wins / tot) * 100)),
                                            (unb_lbl, unbeaten, round((unbeaten / tot) * 100))
                                        ]
                                        for pref_lbl, cnt, pct in checks:
                                            if pct >= min_win_rate:
                                                short_idx = idx_name.split('. ')[1]
                                                opportunities.append({
                                                    'Lig': target_div, 'Tarih': m_date, 'Maç': f"{home} vs {away}",
                                                    'Analiz Edilen': f"{analyzed_team} ({'Ev' if is_h else 'Dep'})",
                                                    'Rakip Tarzı': f"{opp_team} ({short_idx}: {opp_val})",
                                                    'Tercih': pref_lbl, 'Seri': f"{cnt}/{tot} (%{pct})", 'Ort. Gol': avg_g,
                                                    '_div': target_div, '_team': analyzed_team, '_opp': opp_team,
                                                    '_opp_val': opp_val, '_idx': idx_name, '_venue': active_venue,
                                                    '_cnt': cnt, '_tot': tot, '_pct': pct
                                                })
                if opportunities:
                    opp_df = pd.DataFrame(opportunities).sort_values(by=['_pct', '_tot'], ascending=[False, False])
                    show_cols = ['Lig', 'Tarih', 'Maç', 'Analiz Edilen', 'Rakip Tarzı', 'Tercih', 'Seri', 'Ort. Gol']
                    st.success(f"Bültende şampiyon kriterlere uyan **{len(opp_df)} adet** güçlü tarz eşleşmesi bulundu!")
                    st.dataframe(opp_df[show_cols], use_container_width=True, hide_index=True)
                    st.markdown("---")
                    st.subheader("📋 Seçilen Eşleşmenin Geçmiş Maç Tablosu")
                    opp_labels = [f"{r['Maç']} | {r['Analiz Edilen']} vs {r['Rakip Tarzı']} -> {r['Tercih']} ({r['Seri']})" for _, r in opp_df.iterrows()]
                    sel_label = st.selectbox("Tablosunu görmek istediğiniz maçı seçin:", opp_labels)
                    sel_row = opp_df.iloc[opp_labels.index(sel_label)]
                    st.info(f"**Özet:** **{sel_row['Analiz Edilen']}**, **{sel_row['_idx']}** değeri **{scan_threshold}+** olan rakiplere karşı oynadığı **{sel_row['_tot']} maçın {sel_row['_cnt']} tanesinde** **{sel_row['Tercih']}** sonucu aldı. (Maç başı gol ortalaması: **{sel_row['Ort. Gol']}**)")
                    det_df = get_filtered_matches(all_leagues_data[sel_row['_div']], all_indices[sel_row['_div']], sel_row['_team'], sel_row['_idx'], scan_threshold, sel_row['_venue'])
                    next_row = pd.DataFrame([{
                        'Date': sel_row['Tarih'], 'Match': sel_row['Maç'],
                        'Halftime': '?', 'Full time': '?', 'Result': '?', 'BTTS': '?', 'Over 2.5': '?',
                        'Opp. Index': sel_row['_opp_val'], '_total_goals': 0
                    }])
                    det_df = pd.concat([det_df, next_row], ignore_index=True).drop(columns=['_total_goals'])
                    st.dataframe(
                        det_df.style.map(style_table, subset=['Result', 'BTTS', 'Over 2.5', 'Halftime', 'Full time'])
                        .format({'Opp. Index': '{:.1f}'})
                        .background_gradient(subset=['Opp. Index'], cmap='YlGnBu'),
                        use_container_width=True, hide_index=True
                    )
                else:
                    st.warning("Bu filtrelerle eşleşen maç bulunamadı. Min. Maç Sayısını 4'e veya Puan Eşiğini 70'e çekebilirsin.")
        else:
            st.info("👈 GitHub klasörüne `fixtures.xlsx` ekle veya yukarıdan yükle.")
    with tab2:
        st.header("🏆 2026-2027 Arşivi Backtest (11 Endeks)")
        st.markdown("Oynanmış **2026-2027 maç arşivini** tarayarak 11 endeksin geçmişte ne kadar tuttuğunu hesaplar.")
        bt_last_n = st.slider("Her Ligden Test Edilecek Son Maç Sayısı:", 10, 40, 20)
        
        if st.button("🚀 11 Endeks Arşiv Testini Başlat", type="primary"):
            summary_stats = {idx_n: {'hits': 0, 'tot': 0} for idx_n in INDEX_COLS}
            combo_stats = {}
            match_logs = []
            prog = st.progress(0)
            total_lgs = len(all_leagues_data)
            
            for l_idx, (lg_code, bt_df) in enumerate(all_leagues_data.items()):
                if len(bt_df) > 30:
                    start_i = max(25, len(bt_df) - bt_last_n)
                    for i in range(start_i, len(bt_df)):
                        past = bt_df.iloc[:i]
                        curr = bt_df.iloc[i]
                        curr_idx = calculate_team_indices(past)
                        h, a = curr['HomeTeam'], curr['AwayTeam']
                        if h in curr_idx.index and a in curr_idx.index:
                            tot_g = int(curr['FTHG']) + int(curr['FTAG'])
                            is_btts = (curr['FTHG'] > 0 and curr['FTAG'] > 0)
                            ft_str = f"{int(curr['FTHG'])}-{int(curr['FTAG'])}"
                            dt_str = str(curr['Date'])[:10]
                            for idx_name in INDEX_COLS:
                                for tm, op, is_h in [(h, a, True), (a, h, False)]:
                                    if curr_idx.loc[op, idx_name] >= 75:
                                        r_hist = get_filtered_matches(past, curr_idx, tm, idx_name, 75)
                                        if len(r_hist) >= 4:
                                            checks = [
                                                ('2.5 Üst', (r_hist['Over 2.5'] == 'Yes').mean(), tot_g > 2.5),
                                                ('2.5 Alt', (r_hist['Over 2.5'] == 'No').mean(), tot_g < 2.5),
                                                ('KG Var', (r_hist['BTTS'] == 'Yes').mean(), is_btts),
                                                ('KG Yok', (r_hist['BTTS'] == 'No').mean(), not is_btts),
                                                ('MS 1/2', (r_hist['Result'] == 'W').mean(), (curr['FTHG'] > curr['FTAG']) if is_h else (curr['FTAG'] > curr['FTHG']))
                                            ]
                                            for p_name, rate, actual_hit in checks:
                                                if rate >= 0.80:
                                                    summary_stats[idx_name]['tot'] += 1
                                                    if actual_hit:
                                                        summary_stats[idx_name]['hits'] += 1
                                                    c_key = (idx_name, p_name)
                                                    if c_key not in combo_stats:
                                                        combo_stats[c_key] = {'hits': 0, 'tot': 0}
                                                    combo_stats[c_key]['tot'] += 1
                                                    if actual_hit:
                                                        combo_stats[c_key]['hits'] += 1
                                                    match_logs.append({
                                                        'Lig': lg_code, 'Tarih': dt_str, 'Maç': f"{h} vs {a}",
                                                        'Endeks': idx_name, 'Tahmin': p_name,
                                                        'Skor': ft_str, 'Durum': '✅ TUTTU' if actual_hit else '❌ YATTI'
                                                    })
                prog.progress((l_idx + 1) / total_lgs)
                
            res_list = []
            for idx_n, d in summary_stats.items():
                pct = round((d['hits'] / d['tot']) * 100, 1) if d['tot'] > 0 else 0.0
                res_list.append({'Endeks Adı': idx_n, 'Test Edilen Maç': d['tot'], 'Tutan': d['hits'], 'Başarı Oranı (%)': pct})
            st.subheader("📊 1. Genel Endeks Başarı Sıralaması (11 Endeks)")
            st.dataframe(pd.DataFrame(res_list).sort_values(by='Başarı Oranı (%)', ascending=False), use_container_width=True, hide_index=True)
            
            combo_list = []
            for (idx_n, p_n), d in combo_stats.items():
                if d['tot'] >= 5:
                    pct = round((d['hits'] / d['tot']) * 100, 1)
                    combo_list.append({'Endeks Adı': idx_n, 'Bahis Türü': p_n, 'Test Maçı': d['tot'], 'Tutan': d['hits'], 'Başarı (%)': pct})
            if combo_list:
                st.subheader("🎯 2. En Başarılı Endeks + Bahis Kombinasyonları")
                st.dataframe(pd.DataFrame(combo_list).sort_values(by='Başarı (%)', ascending=False), use_container_width=True, hide_index=True)
                
            if match_logs:
                st.subheader("📋 3. Arşivde Test Edilen Geçmiş Maçların Listesi")
                st.dataframe(pd.DataFrame(match_logs).tail(200), use_container_width=True, hide_index=True)

    with tab3:
        st.header("🔍 Tekil Takım ve Lig Analizi")
        tc1, tc2, tc3, tc4, tc5 = st.columns(5)
        with tc1:
            selected_league = st.selectbox("1. Lig Seçin", list(all_leagues_data.keys()), key="t3_lg")
        df_played = all_leagues_data[selected_league]
        indices_df = all_indices[selected_league]
        teams_list = sorted(indices_df.index.tolist())
        with tc2:
            selected_team = st.selectbox("2. Analiz Edilecek Takım", teams_list, key="t3_tm")
        with tc3:
            selected_index = st.selectbox("3. Rakip Oyun Tarzı", INDEX_COLS, key="t3_idx")
        with tc4:
            threshold = st.slider("4. Min. Endeks Eşiği", 50, 95, 75, key="t3_th")
        with tc5:
            upcoming_opp = st.selectbox("5. Sıradaki Rakip", ["Yok"] + [t for t in teams_list if t != selected_team], key="t3_opp")
        t3_venue = st.radio("Saha Filtresi:", ["Tümü", "Sadece İç Saha", "Sadece Deplasman"], horizontal=True)
        res_df = get_filtered_matches(df_played, indices_df, selected_team, selected_index, threshold, t3_venue)
        if len(res_df) > 0:
            avg_goals = round(res_df['_total_goals'].mean(), 2)
            btts_count = (res_df['BTTS'] == 'Yes').sum()
            over25_count = (res_df['Over 2.5'] == 'Yes').sum()
            win_count = (res_df['Result'] == 'W').sum()
            draw_count = (res_df['Result'] == 'D').sum()
            loss_count = (res_df['Result'] == 'L').sum()
            total_m = len(res_df)
            st.subheader(f"📊 {selected_team} vs Yüksek {selected_index} Takımları ({t3_venue})")
            st.info(f"**Özet:** {selected_team}, **{selected_index}** değeri **{threshold}+** olan rakiplere karşı **{total_m} maçta**: **{win_count}G - {draw_count}B - {loss_count}M** | **Ort. Gol:** {avg_goals} | **KG Var:** {btts_count}/{total_m} | **2.5 Üst:** {over25_count}/{total_m}")
            if upcoming_opp != "Yok":
                opp_next_score = indices_df.loc[upcoming_opp, selected_index]
                next_row = pd.DataFrame([{
                    'Date': 'Sıradaki Maç', 'Match': f"{selected_team} vs {upcoming_opp}",
                    'Halftime': '?', 'Full time': '?', 'Result': '?', 'BTTS': '?', 'Over 2.5': '?',
                    'Opp. Index': round(float(opp_next_score), 1), '_total_goals': 0
                }])
                res_df = pd.concat([res_df, next_row], ignore_index=True)
            display_df = res_df.drop(columns=['_total_goals'])
            st.dataframe(
                display_df.style.map(style_table, subset=['Result', 'BTTS', 'Over 2.5', 'Halftime', 'Full time'])
                .format({'Opp. Index': '{:.1f}'})
                .background_gradient(subset=['Opp. Index'], cmap='YlGnBu'),
                use_container_width=True, hide_index=True
            )
            with st.expander("📋 Ligdeki Tüm Takımların 11 Endeks Puanını Gör"):
                st.dataframe(indices_df.sort_values(by=selected_index, ascending=False), use_container_width=True)
        else:
            st.warning(f"{selected_team} takımının seçilen kriterlere uygun oynadığı maç bulunamadı.")
