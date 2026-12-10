import streamlit as st
import pandas as pd
import numpy as np
import glob

st.set_page_config(page_title="Poisson & Taktiksel Maç Analizi", layout="centered")
st.title("⚽ Taktiksel Eşleşme & Poisson Gol Motoru")

repo_excels = glob.glob("*.xlsx") + glob.glob("*.xls")
auto_data = [f for f in repo_excels if "fixture" not in f.lower()]
auto_fixtures = [f for f in repo_excels if "fixture" in f.lower()]

with st.expander("📂 Dosya Durumu / Manuel Yükleme", expanded=False):
    col1, col2 = st.columns(2)
    with col1:
        up_data = st.file_uploader("Ek Sezon Verisi", type=["xlsx", "xls"], accept_multiple_files=True)
    with col2:
        up_fix = st.file_uploader("Ek Fikstür", type=["xlsx", "xls"], accept_multiple_files=True)

data_files = up_data if up_data else auto_data
fixture_files = up_fix if up_fix else auto_fixtures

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
        hg = df[df['HomeTeam'] == team]
        ag = df[df['AwayTeam'] == team]
        tot_g_cnt = len(hg) + len(ag)
        if tot_g_cnt == 0:
            continue
        gf = hg['FTHG'].sum() + ag['FTAG'].sum()
        ga = hg['FTAG'].sum() + ag['FTHG'].sum()
        ht_gf = (hg['HTHG'].sum() + ag['HTAG'].sum()) if 'HTHG' in df.columns else 0
        ht_ga = (hg['HTAG'].sum() + ag['HTHG'].sum()) if 'HTHG' in df.columns else 0
        sh_gf, sh_ga = max(0, gf - ht_gf), max(0, ga - ht_ga)
        
        hs = hg['HS'].sum() if 'HS' in df.columns else 0
        as_ = ag['AS'].sum() if 'AS' in df.columns else 0
        hs_ag = hg['AS'].sum() if 'AS' in df.columns else 0
        as_ag = ag['HS'].sum() if 'HS' in df.columns else 0
        hst = hg['HST'].sum() if 'HST' in df.columns else 0
        ast = ag['AST'].sum() if 'AST' in df.columns else 0
        hst_ag = hg['AST'].sum() if 'AST' in df.columns else 0
        ast_ag = ag['HST'].sum() if 'HST' in df.columns else 0
        hc = hg['HC'].sum() if 'HC' in df.columns else 0
        ac = ag['AC'].sum() if 'AC' in df.columns else 0
        hc_ag = hg['AC'].sum() if 'AC' in df.columns else 0
        ac_ag = ag['HC'].sum() if 'HC' in df.columns else 0
        hf = hg['HF'].sum() if 'HF' in df.columns else 0
        af = ag['AF'].sum() if 'AF' in df.columns else 0
        hy = hg['HY'].sum() if 'HY' in df.columns else 0
        ay = ag['AY'].sum() if 'AY' in df.columns else 0
        
        tot_s = (hs + as_ + hs_ag + as_ag) / tot_g_cnt
        tot_sot = (hst + ast + hst_ag + ast_ag) / tot_g_cnt
        tot_g = (gf + ga) / tot_g_cnt
        shot_dom = (hs + as_) / max(1, (hs + as_ + hs_ag + as_ag))
        sot_dom = (hst + ast) / max(1, (hst + ast + hst_ag + ast_ag))
        corner_dom = (hc + ac) / max(1, (hc + ac + hc_ag + ac_ag))
        shot_quality = ((hst + ast) / max(1, (hs + as_))) * 100
        low_poss_counter = ((1.0 - (shot_dom * 0.6 + corner_dom * 0.4)) * 70) + (shot_quality * 0.3)
        
        all_t = df[(df['HomeTeam'] == team) | (df['AwayTeam'] == team)].tail(5)
        is_h_mask = (all_t['HomeTeam'] == team)
        rec_g = (all_t['FTHG'].where(is_h_mask, all_t['FTAG'])).mean() if len(all_t) > 0 else 0
        rec_sot = (all_t['HST'].where(is_h_mask, all_t['AST'])).mean() if ('HST' in df.columns and len(all_t) > 0) else 0
        momentum_raw = (rec_sot * 0.6 + rec_g * 2.0) - ((hst + ast) / tot_g_cnt * 0.4 + (gf / tot_g_cnt) * 1.2)
        
        away_pts = sum(3 if r['FTAG'] > r['FTHG'] else (1 if r['FTAG'] == r['FTHG'] else 0) for _, r in ag.iterrows()) / max(1, len(ag))
        home_pts = sum(3 if r['FTHG'] > r['FTAG'] else (1 if r['FTHG'] == r['FTAG'] else 0) for _, r in hg.iterrows()) / max(1, len(hg))
        
        odds_val_raw = 0.0
        if h_odds_col and a_odds_col:
            h_imp = (1.0 / hg[h_odds_col].replace(0, np.nan)).mean() if len(hg) > 0 else np.nan
            a_imp = (1.0 / ag[a_odds_col].replace(0, np.nan)).mean() if len(ag) > 0 else np.nan
            vals = [v for v in [h_imp, a_imp] if pd.notna(v)]
            avg_imp = sum(vals) / len(vals) if vals else 0.4
            odds_val_raw = (sot_dom * 100) - (avg_imp * 100)
            
        stats.append({
            'Team': team,
            'Control_Raw': (shot_dom * 0.45 + sot_dom * 0.35 + corner_dom * 0.20) * 100,
            'Counter_Raw': low_poss_counter,
            'Pace_Raw': tot_s * 0.45 + tot_sot * 0.9 + tot_g * 3.5,
            'xG_Raw': ((hst + ast) * 0.4 + (hc + ac) * 0.15 + gf * 0.8) / tot_g_cnt,
            'ShotQ_Raw': shot_quality, 'Mom_Raw': momentum_raw, 'OddsV_Raw': odds_val_raw,
            'Trans_Raw': ((hst + ast) * 0.5 + (hst_ag + ast_ag) * 0.5) / tot_g_cnt,
            'AwayRes_Raw': away_pts * 25 + (ag['FTAG'].mean() if len(ag)>0 else 0) * 15,
            'HomeFort_Raw': home_pts * 25 - (hg['FTAG'].mean() if len(hg)>0 else 0) * 15,
            'H1_Raw': (ht_gf + ht_ga) / tot_g_cnt, 'H2_Raw': (sh_gf + sh_ga) / tot_g_cnt,
            'Press_Raw': ((hf + af) + (hy + ay) * 2.5) / tot_g_cnt,
            'Corner_Raw': (hc + ac + hc_ag + ac_ag) / tot_g_cnt,
            'Lock_Raw': 100.0 / max(0.5, tot_g * 2.5 + tot_sot * 0.4),
            'Leak_Raw': ((hst_ag + ast_ag) * 0.4 + ga * 1.5) / tot_g_cnt
        })
        
    stats_df = pd.DataFrame(stats)
    def normalize(col):
        if col.max() == col.min():
            return 50.0
        return round(((col - col.min()) / (col.max() - col.min())) * 100, 1)
        
    stats_df['Kontrol Endeksi (Topa Hakim)'] = normalize(stats_df['Control_Raw'])
    stats_df['Topu Rakibe Bırakan / Kontra'] = normalize(stats_df['Counter_Raw'])
    stats_df['Yüksek Tempolu Oyun (Pace)'] = normalize(stats_df['Pace_Raw'])
    stats_df['xG Hücum Baskısı'] = normalize(stats_df['xG_Raw'])
    stats_df['Şut Kalitesi / İsabet'] = normalize(stats_df['ShotQ_Raw'])
    stats_df['Son 5 Maç Form İvmesi'] = normalize(stats_df['Mom_Raw'])
    stats_df['Oran Sapması / Değer'] = normalize(stats_df['OddsV_Raw'])
    stats_df['Açık Oyun / Geçiş Hücumu'] = normalize(stats_df['Trans_Raw'])
    stats_df['Deplasman Direnci (Away)'] = normalize(stats_df['AwayRes_Raw'])
    stats_df['Ev Sahibi Kalesi (Home)'] = normalize(stats_df['HomeFort_Raw'])
    stats_df['İlk Yarı Hareketlilik'] = normalize(stats_df['H1_Raw'])
    stats_df['İkinci Yarı Çözülmesi'] = normalize(stats_df['H2_Raw'])
    stats_df['Yüksek Pres / Sertlik'] = normalize(stats_df['Press_Raw'])
    stats_df['Duran Top / Korner Baskısı'] = normalize(stats_df['Corner_Raw'])
    stats_df['Kilit / Kısır Maç'] = normalize(stats_df['Lock_Raw'])
    stats_df['Savunma Zaafiyeti'] = normalize(stats_df['Leak_Raw'])
    return stats_df.set_index('Team')
INDEX_COLS = [
    'Kontrol Endeksi (Topa Hakim)', 'Topu Rakibe Bırakan / Kontra',
    'Yüksek Tempolu Oyun (Pace)', 'xG Hücum Baskısı',
    'Şut Kalitesi / İsabet', 'Son 5 Maç Form İvmesi',
    'Oran Sapması / Değer', 'Açık Oyun / Geçiş Hücumu',
    'Deplasman Direnci (Away)', 'Ev Sahibi Kalesi (Home)',
    'İlk Yarı Hareketlilik', 'İkinci Yarı Çözülmesi',
    'Yüksek Pres / Sertlik', 'Duran Top / Korner Baskısı',
    'Kilit / Kısır Maç', 'Savunma Zaafiyeti'
]

def calc_poisson_xg(df_played, home, away):
    avg_h = max(0.8, df_played['FTHG'].mean())
    avg_a = max(0.6, df_played['FTAG'].mean())
    hg = df_played[df_played['HomeTeam'] == home]
    ag = df_played[df_played['AwayTeam'] == away]
    if len(hg) < 2 or len(ag) < 2:
        return 2.5
    exp_h = (hg['FTHG'].mean() / avg_h) * (ag['FTHG'].mean() / avg_h) * avg_h
    exp_a = (ag['FTAG'].mean() / avg_a) * (hg['FTAG'].mean() / avg_a) * avg_a
    return round(exp_h + exp_a, 2)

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
                'Opp. Index': round(opp_score, 1), '_total_goals': total_goals, '_ht_goals': ht_g
            })
    return pd.DataFrame(filtered_rows)

@st.cache_data
def get_auto_winning_combos(leagues_dict):
    combo_stats = {}
    match_logs = []
    for lg_code, bt_df in leagues_dict.items():
        if len(bt_df) > 30:
            start_i = max(25, len(bt_df) - 22)
            for i in range(start_i, len(bt_df)):
                past = bt_df.iloc[:i]
                curr = bt_df.iloc[i]
                curr_idx = calculate_team_indices(past)
                h, a = curr['HomeTeam'], curr['AwayTeam']
                if h in curr_idx.index and a in curr_idx.index:
                    tot_g = int(curr['FTHG']) + int(curr['FTAG'])
                    ht_tot = (int(curr['HTHG']) + int(curr['HTAG'])) if pd.notna(curr.get('HTHG')) else -1
                    is_btts = (curr['FTHG'] > 0 and curr['FTAG'] > 0)
                    ft_str = f"{int(curr['FTHG'])}-{int(curr['FTAG'])}"
                    dt_str = str(curr['Date'])[:10]
                    for idx_name in INDEX_COLS:
                        for tm, op, is_h in [(h, a, True), (a, h, False)]:
                            if curr_idx.loc[op, idx_name] >= 68:
                                r_hist = get_filtered_matches(past, curr_idx, tm, idx_name, 68)
                                if len(r_hist) >= 3:
                                    ht_v = r_hist[r_hist['_ht_goals'] >= 0]
                                    checks = [
                                        ('1.5 Üst', (r_hist['_total_goals'] > 1.5).mean(), tot_g > 1.5),
                                        ('2.5 Üst', (r_hist['Over 2.5'] == 'Yes').mean(), tot_g > 2.5),
                                        ('2.5 Alt', (r_hist['Over 2.5'] == 'No').mean(), tot_g < 2.5),
                                        ('KG Var', (r_hist['BTTS'] == 'Yes').mean(), is_btts),
                                        ('1X / X2', (r_hist['Result'] != 'L').mean(), (curr['FTHG'] >= curr['FTAG']) if is_h else (curr['FTAG'] >= curr['FTHG'])),
                                        ('MS 1/2', (r_hist['Result'] == 'W').mean(), (curr['FTHG'] > curr['FTAG']) if is_h else (curr['FTAG'] > curr['FTHG']))
                                    ]
                                    if len(ht_v) >= 3 and ht_tot >= 0:
                                        checks.append(('İY 0.5 Üst', (ht_v['_ht_goals'] > 0).mean(), ht_tot > 0))
                                    for p_name, rate, actual_hit in checks:
                                        if rate >= 0.78:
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
    winners = {}
    summary_rows = []
    for (idx_n, p_n), d in combo_stats.items():
        if d['tot'] >= 4:
            pct = round((d['hits'] / d['tot']) * 100, 1)
            summary_rows.append({'Endeks': idx_n, 'Tercih': p_n, 'Test': d['tot'], 'Tutan': d['hits'], 'Başarı (%)': pct})
            if pct >= 70.0:
                winners[(idx_n, p_n)] = pct
    return winners, pd.DataFrame(summary_rows), pd.DataFrame(match_logs)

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
    winning_combos, bt_summary_df, bt_logs_df = get_auto_winning_combos(all_leagues_data)
    
    tab1, tab2, tab3, tab4 = st.tabs([
        "🔥 Kazanan Sistem Bülteni",
        "📈 Oran Büyütme (MS1 / 2.5 Üst)",
        "🏆 16 Endeks Performansı",
        "🔍 Tekil Takım Analizi"
    ])
    
    with tab1:
        if winning_combos:
            st.success(f"🤖 **Otomatik %70+ Başarı Filtresi Aktif** ({len(winning_combos)} Kazanan Sistem devrede)")
        else:
            st.info("🤖 Arşivden yüksek başarılı kombinasyonlar yükleniyor...")
            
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
                selected_dates = st.multiselect("📅 Tarih Seç:", avail_dates, default=avail_dates)
                if selected_dates:
                    fixtures_df = fixtures_df[fixtures_df['Date_Str'].isin(selected_dates)]
                
                opportunities = []
                opp_df = pd.DataFrame()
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
                        poisson_xg = calc_poisson_xg(df_lg, home, away)
                        
                        for analyzed_team, opp_team, is_h in [(home, away, True), (away, home, False)]:
                            for idx_name in INDEX_COLS:
                                opp_val = float(idx_lg.loc[opp_team, idx_name])
                                if opp_val >= 68:
                                    res = get_filtered_matches(df_lg, idx_lg, analyzed_team, idx_name, 68, "Tümü")
                                    tot = len(res)
                                    if tot >= 3:
                                        btts_yes = (res['BTTS'] == 'Yes').sum()
                                        o25_yes = (res['Over 2.5'] == 'Yes').sum()
                                        o15_yes = (res['_total_goals'] > 1.5).sum()
                                        u25_yes = (res['Over 2.5'] == 'No').sum()
                                        wins = (res['Result'] == 'W').sum()
                                        unb = (res['Result'] != 'L').sum()
                                        ht_v = res[res['_ht_goals'] >= 0]
                                        ht05_yes = (ht_v['_ht_goals'] > 0).sum() if len(ht_v) > 0 else 0
                                        avg_g = round(res['_total_goals'].mean(), 2)
                                        
                                        checks = [
                                            ('1.5 Üst', '1.5 Üst', o15_yes, round((o15_yes / tot) * 100), poisson_xg >= 2.25),
                                            ('2.5 Üst', '2.5 Üst', o25_yes, round((o25_yes / tot) * 100), poisson_xg >= 2.65 and avg_g >= 2.75),
                                            ('2.5 Alt', '2.5 Alt', u25_yes, round((u25_yes / tot) * 100), poisson_xg <= 2.15 and avg_g <= 2.05),
                                            ('KG Var', 'KG Var', btts_yes, round((btts_yes / tot) * 100), poisson_xg >= 2.55 and avg_g >= 2.65),
                                            ('1X' if is_h else 'X2', '1X / X2', unb, round((unb / tot) * 100), True),
                                            ('MS 1' if is_h else 'MS 2', 'MS 1/2', wins, round((wins / tot) * 100), True)
                                        ]
                                        if len(ht_v) >= 3:
                                            checks.append(('İY 0.5 Üst', 'İY 0.5 Üst', ht05_yes, round((ht05_yes / len(ht_v)) * 100), poisson_xg >= 2.35))
                                            
                                        for display_pref, bt_key, cnt, pct, p_ok in checks:
                                            if (idx_name, bt_key) not in winning_combos:
                                                continue
                                            if pct >= 75 and p_ok:
                                                bt_acc = winning_combos[(idx_name, bt_key)]
                                                opportunities.append({
                                                    'Lig': target_div, 'Tarih': m_date, 'Maç': f"{home} vs {away}",
                                                    'Analiz Edilen': f"{analyzed_team} ({'Ev' if is_h else 'Dep'})",
                                                    'Rakip Tarzı': f"{opp_team} ({idx_name}: {opp_val})",
                                                    'Tercih': display_pref, 'Seri': f"{cnt}/{tot} (%{pct})",
                                                    '_div': target_div, '_team': analyzed_team, '_opp_val': opp_val,
                                                    '_idx': idx_name, '_cnt': cnt, '_tot': tot, '_bt_acc': bt_acc, '_pct': pct,
                                                    '_wins': wins, '_o25_yes': o25_yes
                                                })
                if opportunities:
                    opp_df = pd.DataFrame(opportunities).sort_values(by=['_bt_acc', '_pct'], ascending=[False, False]).drop_duplicates(subset=['Maç'])
                    st.dataframe(opp_df[['Maç', 'Tercih', 'Seri']], use_container_width=True, hide_index=True)
                    st.markdown("---")
                    st.subheader("📋 Seçilen Maçın Geçmiş Tablosu")
                    opp_labels = [f"{r['Maç']} | {r['Analiz Edilen']} -> {r['Tercih']} ({r['Seri']})" for _, r in opp_df.iterrows()]
                    sel_label = st.selectbox("İncelemek istediğiniz maçı seçin:", opp_labels)
                    sel_row = opp_df.iloc[opp_labels.index(sel_label)]
                    st.info(f"**Özet:** **{sel_row['Analiz Edilen']}**, **{sel_row['_idx']}** değeri **68+** olan rakiplere karşı oynadığı **{sel_row['_tot']} maçın {sel_row['_cnt']} tanesinde** **{sel_row['Tercih']}** sonucu aldı.")
                    det_df = get_filtered_matches(all_leagues_data[sel_row['_div']], all_indices[sel_row['_div']], sel_row['_team'], sel_row['_idx'], 68, "Tümü")
                    next_row = pd.DataFrame([{
                        'Date': sel_row['Tarih'], 'Match': sel_row['Maç'],
                        'Halftime': '?', 'Full time': '?', 'Result': '?', 'BTTS': '?', 'Over 2.5': '?',
                        'Opp. Index': sel_row['_opp_val'], '_total_goals': 0, '_ht_goals': -1
                    }])
                    det_df = pd.concat([det_df, next_row], ignore_index=True).drop(columns=['_total_goals', '_ht_goals'])
                    st.dataframe(
                        det_df.style.map(style_table, subset=['Result', 'BTTS', 'Over 2.5', 'Halftime', 'Full time'])
                        .format({'Opp. Index': '{:.1f}'})
                        .background_gradient(subset=['Opp. Index'], cmap='YlGnBu'),
                        use_container_width=True, hide_index=True
                    )
                else:
                    st.warning("Seçili tarihlerde Poisson + %70 başarı filtresini geçen maç bulunamadı.")
        else:
            st.info("👈 GitHub klasörüne `fixtures.xlsx` ekle veya yukarıdan yükle.")
    with tab2:
        st.header("📈 Oran Büyütme Analizi (1X ➔ MS 1 | 1.5 Üst ➔ 2.5 Üst)")
        st.markdown("Bültende **1X / X2** veya **1.5 Üst** çıkan maçların geçmişteki **doğrudan galibiyet (MS 1/2)** ve **2.5 Üst** gerçekleşme oranını gösterir.")
        if len(opp_df) > 0:
            up_rows = []
            for _, r in opp_df.iterrows():
                tot = r['_tot']
                if r['Tercih'] in ['1X', 'X2']:
                    target_p = 'MS 1' if r['Tercih'] == '1X' else 'MS 2'
                    w_cnt = r['_wins']
                    w_pct = round((w_cnt / tot) * 100)
                    up_rows.append({
                        'Maç': r['Maç'],
                        'Ana Tahmin': f"{r['Tercih']} ({r['Seri']})",
                        'Üst Kademe': target_p,
                        'Üst Seri': f"{w_cnt}/{tot} (%{w_pct})",
                        '_up_pct': w_pct
                    })
                elif r['Tercih'] == '1.5 Üst':
                    o25_cnt = r['_o25_yes']
                    o25_pct = round((o25_cnt / tot) * 100)
                    up_rows.append({
                        'Maç': r['Maç'],
                        'Ana Tahmin': f"1.5 Üst ({r['Seri']})",
                        'Üst Kademe': '2.5 Üst',
                        'Üst Seri': f"{o25_cnt}/{tot} (%{o25_pct})",
                        '_up_pct': o25_pct
                    })
            if up_rows:
                up_df = pd.DataFrame(up_rows).sort_values(by='_up_pct', ascending=False).drop(columns=['_up_pct'])
                st.dataframe(up_df, use_container_width=True, hide_index=True)
            else:
                st.info("Mevcut listede 1X, X2 veya 1.5 Üst kategorisinde maç bulunmuyor.")
        else:
            st.info("Önce 1. sekmede maçların yüklenmesini bekleyin.")

    with tab3:
        st.header("🏆 Arşivdeki 16 Taktiksel Endeks Performansı")
        if len(bt_summary_df) > 0:
            st.dataframe(bt_summary_df.sort_values(by='Başarı (%)', ascending=False), use_container_width=True, hide_index=True)
        if len(bt_logs_df) > 0:
            st.subheader("📋 Arşivde Test Edilen Geçmiş Maçlar")
            st.dataframe(bt_logs_df.tail(150), use_container_width=True, hide_index=True)

    with tab4:
        st.header("🔍 Tekil Takım ve Lig Analizi")
        tc1, tc2, tc3, tc4, tc5 = st.columns(5)
        with tc1:
            selected_league = st.selectbox("1. Lig Seçin", list(all_leagues_data.keys()), key="t4_lg")
        df_played = all_leagues_data[selected_league]
        indices_df = all_indices[selected_league]
        teams_list = sorted(indices_df.index.tolist())
        with tc2:
            selected_team = st.selectbox("2. Analiz Edilecek Takım", teams_list, key="t4_tm")
        with tc3:
            selected_index = st.selectbox("3. Rakip Oyun Tarzı", INDEX_COLS, key="t4_idx")
        with tc4:
            threshold = st.slider("4. Min. Endeks Eşiği", 50, 95, 70, key="t4_th")
        with tc5:
            upcoming_opp = st.selectbox("5. Sıradaki Rakip", ["Yok"] + [t for t in teams_list if t != selected_team], key="t4_opp")
        t4_venue = st.radio("Saha Filtresi:", ["Tümü", "Sadece İç Saha", "Sadece Deplasman"], horizontal=True)
        res_df = get_filtered_matches(df_played, indices_df, selected_team, selected_index, threshold, t4_venue)
        if len(res_df) > 0:
            avg_goals = round(res_df['_total_goals'].mean(), 2)
            btts_count = (res_df['BTTS'] == 'Yes').sum()
            over25_count = (res_df['Over 2.5'] == 'Yes').sum()
            win_count = (res_df['Result'] == 'W').sum()
            draw_count = (res_df['Result'] == 'D').sum()
            loss_count = (res_df['Result'] == 'L').sum()
            total_m = len(res_df)
            st.subheader(f"📊 {selected_team} vs Yüksek {selected_index} Takımları ({t4_venue})")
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
            with st.expander("📋 Ligdeki Tüm Takımların 16 Endeks Puanını Gör"):
                st.dataframe(indices_df.sort_values(by=selected_index, ascending=False), use_container_width=True)
        else:
            st.warning(f"{selected_team} takımının seçilen kriterlere uygun oynadığı maç bulunamadı.")
