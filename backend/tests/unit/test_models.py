from app.db import models
from app.db.base import Base

SPEC_TABLES = {
    "games",
    "players",
    "game_players",
    "card_catalogue",
    "game_card_instances",
    "vision_cameras",
    "vision_sessions",
    "card_observations",
    "game_zones",
    "game_events",
    "recognition_reviews",
    "card_embeddings",
}


def test_all_spec_tables_are_mapped() -> None:
    assert set(Base.metadata.tables) == SPEC_TABLES


def test_unknown_cards_are_representable() -> None:
    # A game card with no confirmed catalogue identity must be storable.
    assert models.GameCardInstance.__table__.c.catalogue_card_id.nullable


def test_catalogue_is_provider_independent() -> None:
    cols = models.CardCatalogue.__table__.c
    assert {"game_system", "data_source", "external_card_id", "ingested_at"} <= set(cols.keys())
