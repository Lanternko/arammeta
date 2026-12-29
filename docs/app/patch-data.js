window.mobilePatch = (() => {
function displayPatch(patch) {
        const m = /^(\d+)(\..+)$/.exec(String(patch || '').trim());
        if (!m) return String(patch || '').trim();
        const major = Number(m[1]);
        return major >= 10 && major < 20 ? `${major + 10}${m[2]}` : m[0];
    }
    const PATCH_NOTES = {
        '26.24': [
            { id: '2134', zh: '高能量場域', en: 'Surge Field', changes: [
                ['重製', 'Rework', '', '施放召喚師技能後展開場域10秒，冷卻60秒。在場內獲得40%跑速、150技能加速，飛彈額外造成對敵傷害的30%。', undefined, '', 'Cast the summoner spell to create a 10s zone (60s cooldown). Inside, gain 40% move speed and 150 ability haste. Missiles repeat 30% of the damage you deal.'],
            ] },
            { id: '3060', zh: '一片歌手', en: 'One-Hit Wonder', changes: [
                ['效果', 'Effect', null, '現在也會轉換單一技能的技能加速。', 'up', null, 'Haste specific to an ability slot now counts toward the conversion.'],
            ] },
            { id: '2141', zh: '究極九頭蛇', en: 'Ultra Hydra', changes: [
                ['主動傷害（目標／其他敵人）', 'Active (target / others)', '6% / 10% 最大生命', '4% / 7% 最大生命', 'down', '6% / 10% max HP', '4% / 7% max HP'],
                ['被動傷害', 'Passive damage', '80%物攻 + 2%最大生命', '60%物攻 + 2%最大生命', 'down', '80% AD + 2% max HP', '60% AD + 2% max HP'],
            ] },
            { id: '2143', zh: '升級突破天際', en: 'Upgrade Sundered Sky', changes: [['已損失生命回復', 'Missing HP restored', '9%', '15%', 'up']] },
            { id: '3052', zh: '讓專業的來', en: 'Hands Off the Talent', changes: [['最遠距離額外命中傷害', 'Extra on-hit damage at max range', '15%額外物攻 + 20%魔攻', '22%額外物攻 + 20%魔攻', 'up', '15% bonus AD + 20% AP', '22% bonus AD + 20% AP']] },
            { id: '1001', zh: '泰坦的決意', en: "Titan's Resolve", changes: [['重型武裝每級所需層數', 'Stacks per Juggernautmaxxing level', '7', '8', 'down']] },
            { id: '3116', zh: '全面擊潰', en: "Take 'em Down Down Down", changes: [['觸發傷害', 'Proc damage', '17%已損失生命', '75–275 + 10%已損失生命', undefined, '17% missing HP', '75–275 + 10% missing HP']] },
            { id: '3018', zh: '狂暴一擊', en: 'Big Shot', changes: [['物攻加成', 'Bonus AD', '25%額外物攻', '40 + 10%額外物攻', undefined, '25% bonus AD', '40 + 10% bonus AD']] },
            { id: '3071', zh: '銅管爆破', en: 'Brass Blast', changes: [
                ['傷害下限', 'Minimum damage', '120–140 + 70%額外物攻 + 50%魔攻', '90–160 + 80%額外物攻 + 60%魔攻', undefined, '120–140 + 70% bonus AD + 50% AP', '90–160 + 80% bonus AD + 60% AP'],
                ['傷害上限', 'Maximum damage', '200–600 + 115%額外物攻 + 80%魔攻', '200–700 + 125%額外物攻 + 90%魔攻', undefined, '200–600 + 115% bonus AD + 80% AP', '200–700 + 125% bonus AD + 90% AP'],
            ] },
        ],
        '26.23': [
            { id: '3265', zh: '全面強化', en: 'Fortified', changes: [['效果', 'Effect', null, '獲得20物防，接著額外物防提高25%。', undefined, null, 'Gain 20 Armor, then increase your bonus Armor by 25%.']] },
            { id: '3264', zh: '祕術衛士', en: 'Mystic Guard', changes: [['效果', 'Effect', null, '獲得20魔防，接著額外魔防提高25%。', undefined, null, 'Gain 20 Magic Resist, then increase your bonus Magic Resist by 25%.']] },
            { id: '3262', zh: '史萊姆時間', en: 'Slime Time', changes: [['效果', 'Effect', null, '每隔幾秒自動施放，從身上噴出一團史萊姆，對鄰近敵軍造成魔法傷害。若命中英雄，會分泌一團黏液，踩過時為你回復生命。', undefined, null, 'Every few seconds, Autocast a burst of slime from your body, dealing magic damage to nearby enemies. If you hit a champion, secrete a blob that heals you when walked over.']] },
            { id: '3263', zh: '亦加堅定', en: 'Steadfaster Presence', changes: [['效果', 'Effect', null, '獲得額外物防、魔防和韌性。生命低於40%最大生命時，此加成會提高。', undefined, null, "Gain bonus Armor, Magic Resist, and Tenacity. This bonus increases when you're below 40% maximum Health."]] },
            { id: '3078', zh: '轟鳴低音', en: 'Boom and the Bass', changes: [['傷害', 'Damage', '50 - 200 + 50%物攻 + 30%魔攻', '50 - 175 + 40%物攻 + 25%魔攻', 'down', '50 - 200 + 50% AD + 30% AP', '50 - 175 + 40% AD + 25% AP']] },
            { id: '3048', zh: '彈跳蜜蜂', en: 'Bouncing Bees', changes: [['普攻傷害百分比', 'Basic Attack Damage Percent', '50 - 100%', '60%', 'down']] },
            { id: '3039', zh: '救贖', en: 'Salvation', changes: [['冷卻時間', 'Cooldown', '90秒', '70秒', 'up', '90s', '70s']] },
        ],
        '26.22': [
            { id: '3049', zh: '裝甲衝擊', en: 'Armored Impact', changes: [['傷害', 'Damage', '50 - 125 + 250%額外物防', '25 - 125 + 220%額外物防', 'down', '50 - 125 + 250% bonus Armor', '25 - 125 + 220% bonus Armor']] },
            { id: '3086', zh: '蜜蜂來襲！！！', en: 'BEES!!!', changes: [
                ['基礎傷害成長', 'Base Damage Scaling', '75 - 200 + 150%額外物攻 + 70%總魔攻', '75 - 140 + 150%額外物攻 + 70%總魔攻', 'down', '75 - 200 + 150% bonus AD + 70% total AP', '75 - 140 + 150% bonus AD + 70% total AP'],
                ['蜂巢飛行時間', 'Hive Travel Time', '0.75秒', '1.1秒', 'down', '.75s', '1.1s'],
            ] },
            { id: '3071', zh: '銅管爆破', en: 'Brass Blast', changes: [
                ['冷卻時間', 'Cooldown', '75秒', '50秒', 'up', '75s', '50s'],
                ['士兵傷害', 'Minion Damage', '', '已移除', 'down', '', 'REMOVED'],
            ] },
            { id: '3088', zh: '血色鈷石', en: 'Crimson Cobalt', changes: [['標記視覺特效', 'Mark VFX', '所有玩家可見', '僅限增幅裝置擁有者可見', undefined, 'Visible to all players', 'Visible only to the augment owner']] },
            { id: '3060', zh: '一片歌手', en: 'One Hit Wonder', changes: [['效果', 'Effect', null, '根據技能加速獲得傷害，但不再受益於技能加速。', undefined, null, '[Ability] gains increased damage based on your Ability Haste but no longer benefits from Ability Haste.']] },
            { id: '2077', zh: '貪婪束縛', en: 'Ravenous Bind', changes: [
                ['額外生命治療係數', 'Bonus Health Heal Ratio', '0.1', '0.12', 'up', '.1', '.12'],
                ['基礎治療量', 'Base Heal', '50 - 200', '75 - 300', 'up'],
            ] },
            { id: '3159', zh: '崛起', en: 'RISE!', changes: [['效果', 'Effect', null, '使用大絕擊殺敵方英雄時會重置冷卻時間，最多3次。', 'up', null, 'Killing enemy champions with your Ultimate resets the cooldown, up to 3 times.']] },
            { id: '2115', zh: '伸縮手掌黏黏樂', en: 'Squishy Slappy Grab', icon: 'assets/icons/squishyslappygrab_large.png', changes: [['每個拉到的目標獲得的護盾', 'Shield per Pulled Target', '50 - 200 + 50%額外物防 + 50%額外魔防', '100 - 300 + 70%額外物防 + 70%額外魔防', 'up', '50 - 200 + 50% bonus Armor + 50% bonus Magic Resistance', '100 - 300 + 70% bonus Armor + 70% bonus Magic Resistance']] },
            { id: '1375', zh: '食魂者', en: 'Soul Eater', changes: [['每層獲得生命', 'Health Gain per Stack', '20', '30', 'up']] },
            { id: '2076', zh: '果斷', en: 'Stay Resolute', changes: [['每次技能命中獲得雙防', 'Armor and Magic Resistance per Ability Hit', '等級1 / 7 / 11 - 1 / 2 / 3', '等級1 / 11 - 2 / 3', 'up', 'Level 1 / 7 / 11 - 1 / 2 / 3', 'Level 1 / 11 - 2 / 3']] },
            { id: '3116', zh: '全面擊潰', en: "Take 'Em Down Down Down", changes: [['五連擊觸發傷害', 'Five-Hit Proc Damage', '（15 + 5%額外攻速 + 0.15%總技能加速）%已損失生命', '17%已損失生命', undefined, '(15 + 5% bonus Attack Speed + 0.15% total Ability Haste)% Missing Health', '17% Missing Health']] },
            { id: '1001', zh: '泰坦的決意', en: "Titan's Resolve", changes: [['每級重型武裝所需層數', 'Stacks of Juggernauting required for each Juggernauting level', '10', '7', 'up']] },
            { id: '3081', zh: '命定武器', en: 'Weapon of Destiny', changes: [
                ['固定物理穿透係數', 'Flat Armor Penetration Scalar', '35', '20', 'down'],
                ['固定魔法穿透係數', 'Flat Magic Penetration Scalar', '25', '15', 'down'],
                ['百分比物理穿透係數', 'Percent Armor Penetration Scalar', '0.25', '0.15', 'down'],
                ['百分比魔法穿透係數', 'Percent Magic Penetration Scalar', '0.15', '0.09', 'down'],
            ] },
        ],
    };

    
return {displayPatch, notes: PATCH_NOTES};
})();