from random import SystemRandom

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOrganizerOrAdmin
from entries.models import Entry
from events.models import Event
from server.api import InputSerializer, Problem, validated

from .models import BracketGame, Match
from .permissions import require_open_protocol
from .serializers import ScoreInput


def draw(event):
    teams = list(event.entries.filter(status=Entry.Status.APPROVED).values_list("pk", flat=True))
    if len(teams) < 2:
        raise Problem("too_few_teams", "Для жеребьёвки нужны хотя бы две допущенные команды.")
    if event.bracket.exists() or Match.objects.filter(home_entry__event=event).exists():
        raise Problem("protocol_started", "Жеребьёвка доступна только до заполнения протокола.")
    SystemRandom().shuffle(teams)
    size = 1 << (len(teams) - 1).bit_length()
    rounds = []
    while size > 1:
        size //= 2
        rounds.append([
            BracketGame(event=event, round_number=len(rounds) + 1, position=i)
            for i in range(size)
        ])
    # В каждой паре первого раунда есть хотя бы одна команда.
    for game in rounds[0]:
        game.home_id = teams.pop()
    for game in rounds[0]:
        if teams:
            game.away_id = teams.pop()
        else:
            advance(game, rounds[1][game.position // 2], game.home_id)
    BracketGame.objects.bulk_create([game for games in rounds for game in games])


def advance(game, following, winner_id):
    if game.position % 2:
        following.away_id = winner_id
    else:
        following.home_id = winner_id


def bracket_data(event):
    rounds = []
    for game in event.bracket.select_related("home__team", "away__team", "match"):
        if len(rounds) < game.round_number:
            rounds.append([])
        rounds[-1].append({
            "id": game.pk, "bye": game.bye,
            "home": game.home.team.name if game.home_id else None,
            "away": game.away.team.name if game.away_id else None,
            "home_score": game.match.home_score if game.match_id else None,
            "away_score": game.match.away_score if game.match_id else None,
            "winner": game.winner.team.name if game.winner else None,
        })
    return rounds


class DrawBracket(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    @transaction.atomic
    def post(self, request, pk):
        event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
        require_open_protocol(request.user, event, Event.Format.TEAM)
        validated(InputSerializer, request.data)
        draw(event)
        return Response(bracket_data(event), status=201)


class BracketScore(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    @transaction.atomic
    def put(self, request, pk, game_id):
        event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
        require_open_protocol(request.user, event, Event.Format.TEAM)
        game = get_object_or_404(event.bracket.select_related("match"), pk=game_id)
        if not (game.home_id and game.away_id):
            raise Problem("missing_team", "У этой пары пока нет двух соперников.")
        scores = validated(ScoreInput, request.data)
        if scores["home_score"] == scores["away_score"]:
            raise Problem("tie", "В матче на выбывание должен быть победитель.", 400)
        winner_id = game.home_id if scores["home_score"] > scores["away_score"] else game.away_id
        following = event.bracket.filter(
            round_number=game.round_number + 1, position=game.position // 2,
        ).first()
        if following and following.match_id and winner_id != game.winner.pk:
            raise Problem("next_round_played", "Следующий матч уже сыгран. Менять победителя нельзя.")
        if following and not following.match_id:
            advance(game, following, winner_id)
            following.save(update_fields=["home", "away"])

        if game.match_id:
            game.match.home_score, game.match.away_score = scores["home_score"], scores["away_score"]
            game.match.save(update_fields=["home_score", "away_score"])
        else:
            game.match = Match.objects.create(home_entry_id=game.home_id, away_entry_id=game.away_id, **scores)
            game.save(update_fields=["match"])
        return Response(bracket_data(event))
