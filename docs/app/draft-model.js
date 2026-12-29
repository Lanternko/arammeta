window.siteRanks = function(DATA){
    const AUG_TIER_MIN_GAMES = 500;
    const AUG_TIER_PCT = [['OP',0.08],['T1',0.17],['T2',0.25],['T3',0.25],['T4',0.17],['T5',0.08]];
    function augTierEntries() {
        const out = [];
        const augs = (DATA && DATA.augs) || {};
        for (const id in augs) {
            const a = augs[id];
            if (a && typeof a.wr === 'number' && (a.g || 0) >= AUG_TIER_MIN_GAMES) {
                out.push({ id: id, wr: a.wr, g: a.g, rawWr: a.rawWr, lift: a.lift, pick: a.pick, rarity: a.rarity || '' });
            }
        }
        return out;
    }
    function computeAugTiers(entries) {
        const byR = {};
        entries.forEach(e => { (byR[e.rarity] = byR[e.rarity] || []).push(e); });
        Object.keys(byR).forEach(rar => {
            const list = byR[rar];
            list.sort((a, b) => b.wr - a.wr);
            const n = list.length;
            let idx = 0, cum = 0;
            AUG_TIER_PCT.forEach(pair => {
                cum += pair[1];
                const cutoff = Math.round(cum * n);
                while (idx < cutoff && idx < n) { list[idx].tier = pair[0]; idx++; }
            });
            while (idx < n) { list[idx].tier = 'T5'; idx++; }
        });
        return entries;
    }
    function draftAssignTier(bayesWr) {
        const w = Number(bayesWr) || 0;
        if (w >= 0.55) return 'OP';
        if (w >= 0.52) return 'T1';
        if (w >= 0.50) return 'T2';
        if (w >= 0.48) return 'T3';
        if (w >= 0.46) return 'T4';
        return 'T5';
    }

return {aug:computeAugTiers(augTierEntries()),champ:draftAssignTier};
};
window.createDraftModel = function (DATA) {
    "use strict";
    function adBin(adShare) {
        if (adShare < 0.35) return '<35% AD';
        if (adShare < 0.45) return '35-45% AD';
        if (adShare < 0.55) return '45-55% AD';
        if (adShare < 0.65) return '55-65% AD';
        return '>=65% AD';
    }

    function countGroup(projectedCount) {
        if (projectedCount < 0.5) return '0';
        if (projectedCount < 1.5) return '1';
        return '2+';
    }

    function frontGroup(projectedCount) {
        return countGroup(projectedCount) + ' front';
    }

    function tableValue(name, key) {
        const config = DATA.recommendation_composition || {};
        const tables = config.tables || {};
        const table = tables[name] || {};
        const raw = table[key];
        return Number.isFinite(Number(raw)) ? Number(raw) : 0;
    }

    function teamComposition(ids) {
        const config = DATA.recommendation_composition || {};
        const thresholds = config.lack_thresholds || {};
        const sums = { phys: 0, magic: 0, true: 0, wave: 0, cc: 0, engage: 0, damage: 0, poke: 0, sustain: 0, front: 0 };
        const roles = { Mage: 0, Marksman: 0 };
        let frontCount = 0;
        ids.forEach(rawId => {
            const info = DATA.champs[String(rawId)];
            if (!info) return;
            const comp = info.comp || {};
            Object.keys(sums).forEach(key => {
                sums[key] += Number(comp[key] || 0);
            });
            if (Number(comp.front || 0) >= 2.0) frontCount += 1;
            (info.tags || []).forEach(tag => {
                if (Object.prototype.hasOwnProperty.call(roles, tag)) roles[tag] += 1;
            });
        });

        const size = Math.max(1, ids.length);
        const projection = 5 / size;
        const thresholdScale = size / 5;
        const adDen = sums.phys + sums.magic;
        const adShare = adDen > 0 ? sums.phys / adDen : 0.5;
        const lacks = {};
        ['wave', 'cc', 'engage', 'damage', 'poke', 'sustain', 'front'].forEach(key => {
            const threshold = Number(thresholds[key] || 0);
            lacks[key] = threshold > 0 && sums[key] < threshold * thresholdScale;
        });
        const allLacks = Object.values(lacks).filter(Boolean).length;
        return {
            adShare,
            lacks,
            sums,
            adBin: adBin(adShare),
            frontGroup: frontGroup(frontCount * projection),
            mageGroup: countGroup(roles.Mage * projection),
            marksmanGroup: countGroup(roles.Marksman * projection),
            waveGroup: lacks.wave ? 'wave lack' : 'wave ok',
            engageGroup: lacks.engage ? 'engage lack' : 'engage ok',
            pokeGroup: lacks.poke ? 'poke lack' : 'poke ok',
            allLacksGroup: countGroup(allLacks * projection),
        };
    }

    function teamCompositionScore(ids) {
        if (!ids.length) return 0;
        const config = DATA.recommendation_composition || {};
        const weights = config.table_weights || {};
        const clamp = Number(config.clamp || 0.05);
        const comp = teamComposition(ids);
        let score = 0;
        score += Number(weights.ad_front || 0) * tableValue('ad_front', `${comp.frontGroup}|${comp.adBin}`);
        score += Number(weights.poke_front || 0) * tableValue('poke_front', `${comp.frontGroup}|${comp.pokeGroup}`);
        score += Number(weights.wave_engage || 0) * tableValue('wave_engage', `${comp.waveGroup}|${comp.engageGroup}`);
        score += Number(weights.all_lacks || 0) * tableValue('all_lacks', comp.allLacksGroup);
        score += Number(weights.mage_ad || 0) * tableValue('mage_ad', `${comp.mageGroup}|${comp.adBin}`);
        score += Number(weights.marksman_ad || 0) * tableValue('marksman_ad', `${comp.marksmanGroup}|${comp.adBin}`);
        const sizeWeight = Math.min(1, Math.max(0, (ids.length - 1) / 4));
        return Math.max(-clamp, Math.min(clamp, score)) * sizeWeight;
    }

    function clampAbs(value, maxAbs) {
        return Math.max(-maxAbs, Math.min(maxAbs, value));
    }

    /** Progressive green/red for signed pp-like values (pair lift, 陣容搭配). */
    function damageMixScore(comp) {
        const mix = (DATA.recommendation_composition || {}).damage_mix || {};
        const target = Number(mix.target_ad_share || 0.4);
        return -Math.abs(Number(comp.adShare || 0.5) - target);
    }

    function recommend(teamPicks) {
    function aggregateRecommendations() {
        if (!teamPicks.length) return [];
        const pickedSet = new Set(teamPicks);
        const want = teamPicks.length;
        const compositionConfig = DATA.recommendation_composition || {};
        const compositionWeight = Number(compositionConfig.weight || 0);
        const damageMixConfig = compositionConfig.damage_mix || {};
        const damageMixWeight = Number(damageMixConfig.weight || 0);
        const damageMixClamp = Number(damageMixConfig.clamp || 0.025);
        const beforeComposition = teamCompositionScore(teamPicks);
        const beforeTeamComp = teamComposition(teamPicks);
        const beforeDamageMix = damageMixScore(beforeTeamComp);
        const byCandidate = new Map();
        teamPicks.forEach(anchorId => {
            const info = DATA.champs[anchorId];
            if (!info) return;
            (info.pairs || []).forEach(entry => {
                const candidateId = String(entry.id);
                if (pickedSet.has(candidateId)) return;
                const row = byCandidate.get(candidateId) || {
                    id: candidateId,
                    coverage: 0,
                    zSum: 0,
                    liftSum: 0,
                    wrSum: 0,
                    minGames: Number.POSITIVE_INFINITY,
                };
                row.coverage += 1;
                row.zSum += entry.z;
                row.liftSum += entry.lift;
                row.wrSum += entry.wr;
                row.minGames = Math.min(row.minGames, entry.g);
                byCandidate.set(candidateId, row);
            });
        });
        return [...byCandidate.values()]
            .map(row => {
                const coverageRatio = row.coverage / want;
                const pairFitScore = row.liftSum / want;
                const afterIds = [...teamPicks, row.id];
                const afterTeamComp = teamComposition(afterIds);
                const compositionDelta = teamCompositionScore(afterIds) - beforeComposition;
                const compositionCoverage = 0.5 + 0.5 * coverageRatio;
                const tableContribution = compositionWeight * compositionDelta * compositionCoverage;
                const damageMixDelta = damageMixScore(afterTeamComp) - beforeDamageMix;
                const damageMixContribution = clampAbs(
                    damageMixWeight * damageMixDelta * compositionCoverage,
                    damageMixClamp,
                );
                const compositionContribution = tableContribution + damageMixContribution;
                return {
                    ...row,
                    full: row.coverage === want,
                    coverageRatio,
                    pairFitScore,
                    compositionDelta,
                    tableContribution,
                    damageMixDelta,
                    damageMixContribution,
                    compositionContribution,
                    beforeAdShare: beforeTeamComp.adShare,
                    afterAdShare: afterTeamComp.adShare,
                    beforeFrontGroup: beforeTeamComp.frontGroup,
                    afterFrontGroup: afterTeamComp.frontGroup,
                    beforePokeGroup: beforeTeamComp.pokeGroup,
                    afterPokeGroup: afterTeamComp.pokeGroup,
                    beforeWaveGroup: beforeTeamComp.waveGroup,
                    afterWaveGroup: afterTeamComp.waveGroup,
                    beforeEngageGroup: beforeTeamComp.engageGroup,
                    afterEngageGroup: afterTeamComp.engageGroup,
                    beforeAllLacksGroup: beforeTeamComp.allLacksGroup,
                    afterAllLacksGroup: afterTeamComp.allLacksGroup,
                    fitScore: pairFitScore + compositionContribution,
                    zAvg: row.zSum / row.coverage,
                    liftAvg: row.liftSum / row.coverage,
                    wrAvg: row.wrSum / row.coverage,
                };
            })
            .sort((a, b) =>
                b.fitScore - a.fitScore ||
                b.pairFitScore - a.pairFitScore ||
                b.liftAvg - a.liftAvg ||
                b.zAvg - a.zAvg ||
                Number(b.full) - Number(a.full) ||
                b.coverage - a.coverage ||
                b.minGames - a.minGames
            );
    }

        return aggregateRecommendations();
    }
    let draftFeatureIndex = null;
    function draftGetFeatureIndex(model) {
        if (draftFeatureIndex && draftFeatureIndex.model === model) return draftFeatureIndex.map;
        const map = Object.create(null);
        (model.feature_names || []).forEach((name, idx) => { map[name] = idx; });
        draftFeatureIndex = { model, map };
        return map;
    }

    function draftAdBinIndex(adShare) {
        if (adShare < 0.35) return 0;
        if (adShare < 0.45) return 1;
        if (adShare < 0.55) return 2;
        if (adShare < 0.65) return 3;
        return 4;
    }

    function draftCountGroupIndex(count) {
        if (count <= 0) return 0;
        if (count === 1) return 1;
        return 2;
    }

    function draftTeamProfile(teamIds, model) {
        const profiles = model.profiles || {};
        const scoreCols = (model.meta && model.meta.score_columns) || [];
        const roleCols = (model.meta && model.meta.role_columns) || [];
        const lackThr = (model.meta && model.meta.lack_thresholds) || {};
        const coreCols = (model.meta && model.meta.core_columns) || [];
        let physical = 0;
        let magic = 0;
        let trueDpm = 0;
        const scoreSums = Object.create(null);
        const roles = Object.create(null);
        scoreCols.forEach(name => { scoreSums[name] = 0; });
        roleCols.forEach(role => { roles[role] = 0; });
        const rows = [];
        for (let i = 0; i < teamIds.length; i += 1) {
            const profile = profiles[String(teamIds[i])];
            if (!profile) return null;
            rows.push(profile);
            physical += Number(profile.physical_dpm) || 0;
            magic += Number(profile.magic_dpm) || 0;
            trueDpm += Number(profile.true_dpm) || 0;
            scoreCols.forEach(name => {
                scoreSums[name] += Number((profile.scores || {})[name]) || 0;
            });
            roleCols.forEach(role => {
                roles[role] += Number((profile.roles || {})[role]) || 0;
            });
        }
        const adApDen = Math.max(physical + magic, 1e-9);
        const allDen = Math.max(physical + magic + trueDpm, 1e-9);
        const adShare = physical / adApDen;
        const trueShare = trueDpm / allDen;
        const lacks = Object.create(null);
        scoreCols.forEach(name => {
            lacks[name] = scoreSums[name] < Number(lackThr[name] || 0) ? 1 : 0;
        });
        const frontCount = rows.reduce((n, profile) => (
            n + ((Number((profile.scores || {}).frontline_score) || 0) >= 2.0 ? 1 : 0)
        ), 0);
        return {
            ad_share: adShare,
            true_share: trueShare,
            ad_ap_balance: 1.0 - Math.abs(adShare - (magic / adApDen)),
            front_count: frontCount,
            front_sum: scoreSums.frontline_score || 0,
            score_sums: scoreSums,
            lacks,
            roles,
            core_lacks_count: coreCols.reduce((n, name) => n + (lacks[name] || 0), 0),
            all_lacks_count: scoreCols.reduce((n, name) => n + (lacks[name] || 0), 0),
        };
    }

    /** Single-team composition feature vector · coef (matches recommend.py). */
    function draftTeamLogitContribution(teamIds, model) {
        const featureNames = model.feature_names || [];
        const coef = model.coef || [];
        if (!featureNames.length || coef.length !== featureNames.length) return null;
        const featIdx = draftGetFeatureIndex(model);
        const x = new Float64Array(featureNames.length);
        for (let i = 0; i < teamIds.length; i += 1) {
            const cid = String(teamIds[i]);
            const fIdx = featIdx[`champion:${cid}`];
            if (fIdx === undefined) return null;
            x[fIdx] = 1;
        }
        if (model.kind === 'champion_lr') {
            let championTotal = 0;
            for (let i = 0; i < coef.length; i += 1) {
                const weight = Number(coef[i]);
                if (!Number.isFinite(weight)) return null;
                championTotal += x[i] * weight;
            }
            return championTotal;
        }
        if (model.kind !== 'composition_lr') return null;
        const team = draftTeamProfile(teamIds, model);
        if (!team) return null;
        const scoreCols = (model.meta && model.meta.score_columns) || [];
        const roleCols = (model.meta && model.meta.role_columns) || [];
        const adBins = (model.meta && model.meta.ad_bins) || [];
        const frontGroups = (model.meta && model.meta.front_groups) || [];
        const waveGroups = (model.meta && model.meta.wave_groups) || [];
        const engageGroups = (model.meta && model.meta.engage_groups) || [];
        const pokeGroups = (model.meta && model.meta.poke_groups) || [];

        const set = (name, value) => {
            const idx = featIdx[name];
            if (idx !== undefined) x[idx] = value;
        };
        set('ad_share', team.ad_share);
        set('ad_ap_balance', team.ad_ap_balance);
        set('true_share', team.true_share);
        set('front_count', team.front_count);
        set('front_sum', team.front_sum);
        set('core_lacks_count', team.core_lacks_count);
        set('all_lacks_count', team.all_lacks_count);
        scoreCols.forEach(name => {
            set(`sum_${name}`, team.score_sums[name] || 0);
            set(`lack_${name}`, team.lacks[name] || 0);
        });
        roleCols.forEach(role => {
            set(`role_${String(role).toLowerCase()}`, team.roles[role] || 0);
        });

        const adBin = adBins[draftAdBinIndex(team.ad_share)];
        const frontGroup = frontGroups[draftCountGroupIndex(team.front_count)];
        const waveGroup = waveGroups[team.lacks.wave_clear_score === 0 ? 1 : 0];
        const engageGroup = engageGroups[team.lacks.engage_score === 0 ? 1 : 0];
        const pokeGroup = pokeGroups[team.lacks.poke_score === 0 ? 1 : 0];
        if (frontGroup && adBin) set(`ad_front:${frontGroup}:${adBin}`, 1);
        if (waveGroup && engageGroup) set(`wave_engage:${waveGroup}:${engageGroup}`, 1);
        if (frontGroup && pokeGroup) set(`poke_front:${frontGroup}:${pokeGroup}`, 1);
        roleCols.forEach(role => {
            if (adBin) set(`role_ad:${adBin}:${String(role).toLowerCase()}`, team.roles[role] || 0);
        });

        let total = 0;
        for (let i = 0; i < coef.length; i += 1) total += x[i] * Number(coef[i] || 0);
        return total;
    }

    /** Full 5v5 LR: composition model when healthy, champion-only fallback otherwise. */
    function draftCompositionLrWinrate(allyIds, enemyIds) {
        const model = DATA && DATA.draftModel;
        if (!model || (model.kind !== 'composition_lr' && model.kind !== 'champion_lr')) return null;
        if (!Array.isArray(allyIds) || !Array.isArray(enemyIds) || allyIds.length !== 5 || enemyIds.length !== 5) {
            return null;
        }
        const myLogit = draftTeamLogitContribution(allyIds, model);
        const enemyLogit = draftTeamLogitContribution(enemyIds, model);
        if (myLogit == null || enemyLogit == null) return null;
        const logit = myLogit - enemyLogit + Number(model.intercept || 0);
        return 1 / (1 + Math.exp(-logit));
    }

    return { recommend, composition: teamComposition, winRate: draftCompositionLrWinrate };
};
