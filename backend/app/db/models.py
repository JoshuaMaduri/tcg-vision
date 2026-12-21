"""Initial persistence schema (spec section 8).

Conventions:
* Domain enumerations (zone types, statuses, visibility...) are stored as text and validated in
  the domain layer, so adding a game system or zone does not require a database enum migration.
* Positions and polygons are stored in *normalized playmat coordinates* (0..1), never pixels.
* ``card_observations`` and ``game_events`` use bigint identity keys: they are high-volume and
  ``game_events.id`` doubles as the total order of the append-only event log.
* Catalogue references are nullable on game cards: an unrecognised card is a valid state and
  must never be filled in with a guess.
"""

import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Game(Base):
    __tablename__ = "games"

    id: Mapped[uuid.UUID] = _uuid_pk()
    game_system: Mapped[str] = mapped_column(String(32), nullable=False, default="yugioh")
    game_format: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    configuration: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = _created_at()


class Player(Base):
    __tablename__ = "players"

    id: Mapped[uuid.UUID] = _uuid_pk()
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = _created_at()


class GamePlayer(Base):
    __tablename__ = "game_players"
    __table_args__ = (
        UniqueConstraint("game_id", "seat"),
        UniqueConstraint("game_id", "player_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    game_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("games.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    player_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    seat: Mapped[int] = mapped_column(Integer, nullable=False)
    controller_side: Mapped[str] = mapped_column(String(16), nullable=False)


class CardCatalogue(Base):
    """Provider-independent card reference data (spec section 9)."""

    __tablename__ = "card_catalogue"
    __table_args__ = (UniqueConstraint("game_system", "data_source", "external_card_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    game_system: Mapped[str] = mapped_column(String(32), nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    external_card_id: Mapped[str] = mapped_column(String(64), nullable=False)
    card_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    card_type: Mapped[str | None] = mapped_column(String(64))
    artwork_url: Mapped[str | None] = mapped_column(Text)
    # ``metadata`` is reserved on declarative classes, so the attribute name differs.
    card_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    ingested_at: Mapped[datetime] = _created_at()
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GameCardInstance(Base):
    """A physical card within one game. Distinct from tracker IDs, which are temporary."""

    __tablename__ = "game_card_instances"

    id: Mapped[uuid.UUID] = _uuid_pk()
    game_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("games.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    catalogue_card_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("card_catalogue.id", ondelete="RESTRICT"), index=True
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT")
    )
    controller_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT")
    )
    current_zone: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown_zone")
    previous_zone: Mapped[str | None] = mapped_column(String(64))
    current_orientation: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    face_state: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    visibility: Mapped[str] = mapped_column(String(16), nullable=False, default="private")
    recognition_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    recognition_confidence: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class VisionCamera(Base):
    __tablename__ = "vision_cameras"

    id: Mapped[uuid.UUID] = _uuid_pk()
    camera_name: Mapped[str] = mapped_column(String(100), nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    calibration_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created_at()


class VisionSession(Base):
    __tablename__ = "vision_sessions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    game_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("games.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    camera_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vision_cameras.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CardObservation(Base):
    """One card sighting from the vision engine. ``tracking_id`` is the tracker's temporary ID."""

    __tablename__ = "card_observations"
    __table_args__ = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),
        Index("ix_card_observations_session_observed_at", "session_id", "observed_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vision_sessions.id", ondelete="RESTRICT"), nullable=False
    )
    tracking_id: Mapped[int | None] = mapped_column(Integer)
    game_card_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("game_card_instances.id", ondelete="RESTRICT"), index=True
    )
    bounding_box: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    position: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GameZone(Base):
    __tablename__ = "game_zones"
    __table_args__ = (Index("ix_game_zones_game_player", "game_id", "player_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    game_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("games.id", ondelete="RESTRICT"), nullable=False
    )
    # Nullable: some zones (e.g. Extra Monster Zones) are shared between players.
    player_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT")
    )
    zone_type: Mapped[str] = mapped_column(String(64), nullable=False)
    # List of [x, y] vertices in normalized playmat coordinates.
    polygon: Mapped[list[list[float]]] = mapped_column(JSONB, nullable=False)


class GameEvent(Base):
    """Append-only event log. UPDATE/DELETE are blocked by a database trigger."""

    __tablename__ = "game_events"
    __table_args__ = (
        Index("ix_game_events_game_id_id", "game_id", "id"),
        Index("ix_game_events_game_id_created_at", "game_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    game_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("games.id", ondelete="RESTRICT"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    event_data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = _created_at()


class RecognitionReview(Base):
    __tablename__ = "recognition_reviews"

    id: Mapped[uuid.UUID] = _uuid_pk()
    observation_id: Mapped[int] = mapped_column(
        ForeignKey("card_observations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    suggested_card_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("card_catalogue.id", ondelete="RESTRICT")
    )
    confirmed_card_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("card_catalogue.id", ondelete="RESTRICT")
    )
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    created_at: Mapped[datetime] = _created_at()
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CardEmbedding(Base):
    """Reference image embeddings.

    The vector column is dimensionless until an embedding model is selected (Phase 2); the
    approximate-nearest-neighbour index is created in that phase's migration. ``dimensions`` is
    stored so mixed model versions can be filtered safely.
    """

    __tablename__ = "card_embeddings"
    __table_args__ = (
        UniqueConstraint("catalogue_card_id", "model_version", "reference_image_key"),
        Index("ix_card_embeddings_model_version", "model_version"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    catalogue_card_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("card_catalogue.id", ondelete="RESTRICT"), nullable=False
    )
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    # Distinguishes alternate artworks / printings of the same catalogue card.
    reference_image_key: Mapped[str] = mapped_column(String(255), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(), nullable=False)
    created_at: Mapped[datetime] = _created_at()
