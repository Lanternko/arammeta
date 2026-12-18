"""Shared item identities and exclusions for build recommendations."""

# Never recommended next to 命定武器, though they still count toward the
# legendary-item strata: these 6000-gold upgraded items (究極九頭蛇 226668,
# 虛空獻祭 223069, 烏莉特的法帽 228002) are not picks players can aim for.
DESTINY_EXCLUDED_ITEM_IDS = frozenset({223069, 226668, 228002})
# Augment quest / anvil rewards — not shop-buildable core items. Exclude from
# build recs and 版本變動 item ladders so they don't crowd out real purchases.
# IDs cover base + mode-remapped catalogue variants (CDragon often keeps several).
AUGMENT_GATED_ITEM_IDS = frozenset({
    223069,  # Void Immolation (Icathia's Fall / Sunfire+Hollow fuse)
    228002,  # Wooglet's Witchcap
    1111,    # Jarvan I's
    4403,    # The Golden Spatula
    224403,  # The Golden Spatula (mode id)
    664403,  # The Golden Spatula (mode id)
    994403,  # Golden Spatula (LCU / live Mayhem id)
})
DESTINY_FOLLOWUP_EXCLUSIONS = DESTINY_EXCLUDED_ITEM_IDS | AUGMENT_GATED_ITEM_IDS

STACKED_ITEM_IDS = {3003: 3040, 3004: 3042, 3119: 3121}


def canonical_item_id(item_id: int, item_meta: dict[int, dict]) -> int:
    """Use the stacked identity when its metadata is available."""
    stacked = STACKED_ITEM_IDS.get(item_id, item_id)
    return stacked if stacked in item_meta else item_id


def item_families_payload(item_meta: dict[int, dict]) -> dict[str, dict]:
    """Keep the pre-stack identity for icons, names and merge explanations."""
    return {
        str(stacked): {
            key: item_meta[base].get(key, "")
            for key in ("id", "name", "name_zh", "name_en", "icon")
        }
        for base, stacked in STACKED_ITEM_IDS.items()
        if base in item_meta and stacked in item_meta
    }
