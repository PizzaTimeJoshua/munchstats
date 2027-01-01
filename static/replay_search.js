var t = window.msT || function (s) { return s; };

// The language dates are written in: the browser's own, unless the page is in
// another one, where its day and month could be read the wrong way round.
var dateLang = (function () {
    var page = document.documentElement.lang || "en";
    return page === "en" || (navigator.language || "").split("-")[0] === page ? undefined : page;
})();

$(document).ready(function() {
    // The replays on screen, so the usage score toggle can redraw them.
    var shownReplays = [];
    // The latest load of each view. An answer to an earlier one is dropped: it
    // can come last, and would replace what was asked for since.
    var replaysLoad = 0;
    var rankingsLoad = 0;
    // The options each view was last loaded for. A view opened with others
    // picked since loads again, so both always show the same search.
    var replaysFor = null;
    var rankingsFor = null;

    // The default list is the first format's; /replays/<format>/ needs its own.
    if ($('#formatSelect').prop('selectedIndex') === 0) {
        defaultReplays();
    } else {
        loadReplays();
    }

    // View tab switching
    $('.view-tab').on('click', function() {
        var view = $(this).data('view');
        $('.view-tab').removeClass('active');
        $(this).addClass('active');
        $('.view-content').removeClass('active');
        $('#' + view + 'View').addClass('active');
        if (view === 'rankings') {
            if (rankingsFor !== JSON.stringify(rankingsOptions())) {
                loadTeamRankings();
            }
        } else if (replaysFor !== JSON.stringify(replaysOptions())) {
            loadReplays();
        }
    });

    $('#ratingToggle').on('change', function() {
        $('#ratingValue').toggle(this.checked);
    });

    // What the next search can do, so it goes by the format picked, not by the
    // replays on screen.
    function updateUsageScoreOptions() {
        var on = $('#usageScoreToggle').is(':checked');
        var hasUsage = $('#formatSelect option:selected').is('[data-has-usage]');
        $('#usageScoreExplained').toggle(on);
        $('#usageScoreMissing').toggle(on && !hasUsage);
        $('#usageScoreValue').toggle(on && hasUsage);
    }

    $('#formatSelect').on('change', updateUsageScoreOptions);

    $('#usageScoreToggle').on('change', function() {
        updateUsageScoreOptions();
        if (shownReplays.length > 0) {
            updateReplays(shownReplays);
        }
    });

    // Reload replays when the "Load" button is clicked
    $('#loadButton').on('click', function() {
        if ($('.view-tab[data-view="rankings"]').hasClass('active')) {
            loadTeamRankings();
        } else {
            loadReplays();
        }
    });

    // Delegated click handler for non-Bo3 replay cards
    $(document).on('click', 'button.team-container', function() {
        var replayId = $(this).data('replay-id');
        var title = decodeURIComponent($(this).data('replay-title'));
        openReplayModal(replayId, title);
    });

    // Delegated click handler for Bo3 game buttons
    $(document).on('click', '.bo3-game-btn', function() {
        var replayId = $(this).data('replay-id');
        var bo3 = JSON.parse(decodeURIComponent($(this).data('bo3')));
        var title = decodeURIComponent($(this).data('bo3-title'));
        var gameIndex = $(this).data('game-index');
        openReplayModal(replayId, title, bo3, gameIndex);
    });

    function getFormatDisplayName() {
        return $('#formatSelect option:selected').text();
    }

    // What the search box and filters ask of each view. Top Teams goes by the
    // format and Pokemon alone.
    function replaysOptions() {
        return {
            pokemon_search: $('#pokemonValue').val(),
            filter_format: $('#formatSelect').val(),
            filter_battleused: $('#usedToggle').is(':checked'),
            filter_rating_enabled: $('#ratingToggle').is(':checked'),
            filter_rating: $('#ratingValue').val(),
            filter_usage_score_enabled: $('#usageScoreToggle').is(':checked'),
            filter_usage_score: $('#usageScoreValue').val(),
            filter_winner: $('#winnerToggle').is(':checked'),
            filter_players: $('#playerValue').val(),
            filter_all_pokemon: $('#allPokemon').is(':checked'),
            filter_bots: $('#botToggle').is(':checked')
        };
    }

    function rankingsOptions() {
        return {
            format: $('#formatSelect').val(),
            limit: 50,
            pokemon_search: $('#pokemonValue').val(),
            filter_all_pokemon: $('#allPokemon').is(':checked')
        };
    }

    function defaultReplays() {
        var load = ++replaysLoad;
        replaysFor = JSON.stringify(replaysOptions());
        $('#replays-list').empty();
        $('#replay-header').removeClass('visible');
        $('#loadingText').toggle(true);
        $.ajax({
            url: '/replays/api/default',
            method: 'GET',
            success: function(data) {
                if (load !== replaysLoad) return;
                updateReplays(data, getFormatDisplayName());
            },
            error: function(error) {
                console.error('Error fetching replays:', error);
                if (load !== replaysLoad) return;
                replaysFor = null;
                $('#errorText').toggle(true);
                $('#loadingText').toggle(false);
            }
        });
    }

    // The notes above a view's results, as the server says in headers: names
    // that are no Pokemon, and forms that team lists do not tell from their
    // base form (a Mega, Urshifu-Rapid-Strike). Without an xhr, none.
    function updateNotes(view, results, xhr) {
        var unknown = JSON.parse((xhr && xhr.getResponseHeader('X-Replays-Unknown')) || '[]').join(', ');
        $(view + ' .unknown-note').toggle(unknown !== '')
            .text(t('Pokemon not recognized: {names}').replace('{names}', function() { return unknown; }));
        var lost = !!xhr && results.length > 0 && xhr.getResponseHeader('X-Replays-Base-Form') === '1';
        $(view + ' .base-form-note').toggle(lost);
    }

    function loadReplays() {
        var load = ++replaysLoad;
        var options = replaysOptions();
        replaysFor = JSON.stringify(options);
        shownReplays = [];
        updateNotes('#replaysView', []);
        $('#replays-list').empty();
        $('#replay-header').removeClass('visible');
        $('#loadingText').toggle(true);
        $('#errorText').toggle(false);
        $('#noReplaysText').toggle(false);

        $.ajax({
            url: '/replays/api/search',
            method: 'GET',
            data: options,
            success: function(data, status, xhr) {
                if (load !== replaysLoad) return;
                updateReplays(data, getFormatDisplayName());
                updateNotes('#replaysView', data, xhr);
            },
            error: function(error) {
                console.error('Error fetching replays:', error);
                if (load !== replaysLoad) return;
                replaysFor = null;
                $('#errorText').toggle(true);
                $('#loadingText').toggle(false);
            }
        });
    }

    function updateReplays(replays, format) {
        shownReplays = replays;
        $('#replays-list').empty();
        $('#loadingText').toggle(false);

        if (replays.length < 1) {
            $('#noReplaysText').toggle(true);
            $('#replay-header').removeClass('visible');
            return;
        }

        // Show Games column only if any replay is Bo3
        var hasBo3 = replays.some(function(r) { return r[9].includes("Bo3"); });
        var header = $('#replay-header');
        var gamesCol = $('#header-games-col');
        if (hasBo3) {
            header.addClass('has-games');
            gamesCol.text(t('Games')).show();
        } else {
            header.removeClass('has-games');
            gamesCol.text('').hide();
        }
        header.addClass('visible');

        // A format with no ladder stats yet has null for every score.
        var showUsageScore = $('#usageScoreToggle').is(':checked') && replays[0][7][0] !== null;

        replays.forEach(function(replay) {
            var bo3 = replay[9].includes("Bo3");

            // Build sprite HTML inline (dim Pokemon not brought to battle)
            var p1Brought = replay[10] ? replay[10][0] : [];
            var p2Brought = replay[10] ? replay[10][1] : [];
            var winnerIdx = replay[11] || 0;

            var p1Sprites = '';
            replay[4][0].forEach(function(idx, i) {
                var brought = p1Brought.length === 0 || p1Brought[i] !== false;
                p1Sprites += spriteHTML(idx, brought);
            });
            var p2Sprites = '';
            replay[4][1].forEach(function(idx, i) {
                var brought = p2Brought.length === 0 || p2Brought[i] !== false;
                p2Sprites += spriteHTML(idx, brought);
            });

            var li_item = '<li>';
            var gamesClass = hasBo3 ? ' has-games' : '';

            if (bo3) {
                li_item += '<div class="team-container' + gamesClass + '">';
            } else {
                var replayTitle = encodeURIComponent(replay[3][0] + ' vs ' + replay[3][1]);
                li_item += '<button class="team-container' + gamesClass + '" data-replay-id="' + esc(replay[0]) + '" data-replay-title="' + replayTitle + '">';
            }

            // Col 1: Rating
            li_item += '<div class="grid-item">' + replay[1] + '</div>';

            // Col 2: Player 1
            var p1Win = winnerIdx === 1;
            li_item += '<div class="grid-item player-cell">';
            li_item += '<div class="player-name">' + esc(replay[3][0]) + (p1Win ? '<span class="winner-badge">' + t('W') + '</span>' : '') + '</div>';
            li_item += '<div class="sprite-container">' + p1Sprites + '</div>';
            if (showUsageScore) {
                li_item += '<div class="usage-score">' + t('Usage') + ': ' + parseFloat(replay[7][0]).toFixed(2) + '</div>';
            }
            li_item += '</div>';

            // Col 3: Player 2
            var p2Win = winnerIdx === 2;
            li_item += '<div class="grid-item player-cell">';
            li_item += '<div class="player-name">' + esc(replay[3][1]) + (p2Win ? '<span class="winner-badge">' + t('W') + '</span>' : '') + '</div>';
            li_item += '<div class="sprite-container">' + p2Sprites + '</div>';
            if (showUsageScore) {
                li_item += '<div class="usage-score">' + t('Usage') + ': ' + parseFloat(replay[7][1]).toFixed(2) + '</div>';
            }
            li_item += '</div>';

            // Col 4: Score
            li_item += '<div class="grid-item">' + replay[5] + '</div>';

            // Col 5: Date
            var upload_time = new Date(replay[6] * 1000);
            li_item += '<div class="grid-item">' + upload_time.toLocaleDateString(dateLang) + '</div>';

            // Col 6: Games column (only when hasBo3)
            if (hasBo3) {
                if (bo3) {
                    li_item += '<div class="grid-item">';
                    var bo3Attr = encodeURIComponent(JSON.stringify(replay[8]));
                    var bo3Title = replay[3][0] + ' vs ' + replay[3][1];
                    var bo3TitleAttr = encodeURIComponent(bo3Title);
                    for (var gi = 0; gi < 3; gi++) {
                        if (replay[8][gi] != "") {
                            li_item += '<button class="game-btn bo3-game-btn" data-replay-id="' + esc(replay[8][gi]) + '" data-bo3="' + bo3Attr + '" data-bo3-title="' + bo3TitleAttr + '" data-game-index="' + gi + '">' + t('Game') + ' ' + (gi + 1) + '</button>';
                        } else {
                            li_item += '<button class="game-btn disabled"><s>' + t('Game') + ' ' + (gi + 1) + '</s></button>';
                        }
                    }
                    li_item += '</div>';
                } else {
                    li_item += '<div class="grid-item"></div>';
                }
            }

            if (bo3) {
                li_item += '</div>';
            } else {
                li_item += '</button>';
            }

            li_item += '</li>';
            $('#replays-list').append(li_item);
        });
    }

    // Player names are whatever a player typed on Showdown, < and " included.
    function esc(text) {
        return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;')
            .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function spriteHTML(index, brought) {
        var columnIndex = index % 12;
        var rowIndex = Math.floor(index / 12);
        var cls = 'sprite' + (brought === false ? ' sprite-benched' : '');
        return '<div class="' + cls + '" style="background-position: -' + (columnIndex * 40) + 'px -' + (rowIndex * 30) + 'px"></div>';
    }

    function loadTeamRankings() {
        var load = ++rankingsLoad;
        var options = rankingsOptions();
        rankingsFor = JSON.stringify(options);
        $('#rankings-list').empty();
        updateNotes('#rankingsView', []);
        $('#rankingsLoadingText').toggle(true);
        $('#rankingsNoDataText').toggle(false);
        $('#rankingsErrorText').toggle(false);
        $('#rankings-format-name').text(getFormatDisplayName());

        $.ajax({
            url: '/replays/api/rankings',
            method: 'GET',
            data: options,
            success: function(data, status, xhr) {
                if (load !== rankingsLoad) return;
                $('#rankingsLoadingText').toggle(false);
                updateNotes('#rankingsView', data, xhr);
                if (data.length === 0) {
                    $('#rankingsNoDataText').toggle(true);
                    return;
                }
                renderTeamRankings(data);
            },
            error: function() {
                if (load !== rankingsLoad) return;
                rankingsFor = null;
                $('#rankingsLoadingText').toggle(false);
                $('#rankingsErrorText').toggle(true);
            }
        });
    }

    function renderTeamRankings(teams) {
        var container = $('#rankings-list');
        container.empty();

        teams.forEach(function(team, idx) {
            var rank = idx + 1;
            var spritesHtml = '';
            for (var i = 0; i < team.sprites.length; i++) {
                spritesHtml += spriteHTML(team.sprites[i]);
            }

            var namesHtml = '';
            for (var i = 0; i < team.team.length; i++) {
                namesHtml += '<span>' + esc(team.team[i]) + '</span>';
            }

            var hasBo3 = team.replays.some(function(r) {
                return r.bo3_matches && r.bo3_matches.filter(function(m) { return m !== ''; }).length > 1;
            });

            var gridCols = hasBo3 ? '1fr 1fr 80px 80px 80px' : '1fr 1fr 80px 80px';
            var replaysHtml = '<div class="team-rank-replay-header" style="grid-template-columns:' + gridCols + '">' +
                [t('Player'), t('Opponent'), t('Rating'), t('Result')].concat(hasBo3 ? [t('Games')] : []).map(function(name) {
                    return '<div>' + name + '</div>';
                }).join('') + '</div>';

            team.replays.forEach(function(r) {
                var resultClass = r.won ? 'replay-won' : 'replay-lost';
                var resultText = r.won ? t('W') : t('L');
                var bo3Count = r.bo3_matches ? r.bo3_matches.filter(function(m) { return m !== ''; }).length : 0;
                var isBo3 = bo3Count > 1;
                var gamesHtml = '';

                if (isBo3) {
                    var bo3Attr = encodeURIComponent(JSON.stringify(r.bo3_matches));
                    var bo3Title = encodeURIComponent(r.player + ' vs ' + r.opponent);
                    for (var gi = 0; gi < r.bo3_matches.length; gi++) {
                        if (r.bo3_matches[gi] !== '') {
                            gamesHtml += '<button class="game-btn bo3-game-btn" data-replay-id="' + esc(r.bo3_matches[gi]) + '" data-bo3="' + bo3Attr + '" data-bo3-title="' + bo3Title + '" data-game-index="' + gi + '">G' + (gi + 1) + '</button>';
                        } else {
                            gamesHtml += '<button class="game-btn disabled"><s>G' + (gi + 1) + '</s></button>';
                        }
                    }
                }

                var replayAttrs = isBo3 ? '' : ' data-replay-id="' + esc(r.id) + '" data-replay-title="' + encodeURIComponent(r.player + ' vs ' + r.opponent) + '"';
                replaysHtml += '<div class="team-rank-replay-row' + (isBo3 ? '' : ' clickable-replay') + '"' + replayAttrs + ' style="grid-template-columns:' + gridCols + '">' +
                    '<div>' + esc(r.player) + '</div>' +
                    '<div>' + esc(r.opponent) + '</div>' +
                    '<div>' + r.rating + '</div>' +
                    '<div class="' + resultClass + '">' + resultText + '</div>' +
                    (hasBo3 ? '<div>' + gamesHtml + '</div>' : '') +
                    '</div>';
            });

            var card = '<div class="team-rank-card">' +
                '<div class="team-rank-header">' +
                    '<div class="team-rank-number">#' + rank + '</div>' +
                    '<div class="team-rank-sprites">' + spritesHtml + '</div>' +
                    '<div class="team-rank-stats">' +
                        '<div class="team-rank-stat"><span class="team-rank-stat-label">' + t('Record') + '</span><span class="team-rank-stat-value">' + team.wins + '-' + team.losses + '</span></div>' +
                        '<div class="team-rank-stat"><span class="team-rank-stat-label">' + t('Win Rate') + '</span><span class="team-rank-stat-value">' + team.win_rate + '%</span></div>' +
                        '<div class="team-rank-stat"><span class="team-rank-stat-label">' + t('Avg Rating') + '</span><span class="team-rank-stat-value">' + team.avg_rating + '</span></div>' +
                        '<div class="team-rank-stat"><span class="team-rank-stat-label">' + t('Max Rating') + '</span><span class="team-rank-stat-value">' + team.max_rating + '</span></div>' +
                        '<div class="team-rank-stat"><span class="team-rank-stat-label">' + t('Battles') + '</span><span class="team-rank-stat-value">' + team.total_battles + '</span></div>' +
                    '</div>' +
                    '<div class="team-rank-expand">&#9660;</div>' +
                '</div>' +
                '<div class="team-rank-names">' + namesHtml + '</div>' +
                '<div class="team-rank-replays">' + replaysHtml + '</div>' +
                '</div>';

            container.append(card);
        });
    }

    // Toggle expand/collapse on header or names click
    $('#rankings-list').on('click', '.team-rank-header, .team-rank-names', function() {
        $(this).closest('.team-rank-card').toggleClass('expanded');
    });

    // Open replay modal for non-Bo3 replay rows in team rankings
    $('#rankings-list').on('click', '.clickable-replay', function() {
        var replayId = $(this).data('replay-id');
        var title = decodeURIComponent($(this).data('replay-title'));
        openReplayModal(replayId, title);
    });
});

// Replay Modal
var currentBo3Data = null;

function openReplayModal(replayId, title, bo3Matches, gameIndex) {
    var modal = document.getElementById('replayModal');
    var iframe = document.getElementById('replayIframe');
    var titleEl = document.getElementById('replayModalTitle');
    var extLink = document.getElementById('replayExternalLink');
    var gamesEl = document.getElementById('replayModalGames');

    titleEl.textContent = title || t('Replay Viewer');
    extLink.href = 'https://replay.pokemonshowdown.com/' + replayId;
    iframe.src = '/replays/watch/' + replayId;
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';

    if (bo3Matches && bo3Matches.length > 0) {
        currentBo3Data = {
            matches: bo3Matches,
            title: title || t('Replay'),
            activeGame: gameIndex || 0
        };
        titleEl.textContent = bo3GameTitle();
        renderBo3GameButtons();
    } else {
        currentBo3Data = null;
        gamesEl.innerHTML = '';
    }
}

function bo3GameTitle() {
    return currentBo3Data.title + ' - ' + t('Game') + ' ' + (currentBo3Data.activeGame + 1);
}

function renderBo3GameButtons() {
    var gamesEl = document.getElementById('replayModalGames');
    if (!currentBo3Data) { gamesEl.innerHTML = ''; return; }

    var html = '';
    for (var i = 0; i < currentBo3Data.matches.length; i++) {
        var matchId = currentBo3Data.matches[i];
        var isActive = (i === currentBo3Data.activeGame);
        var isDisabled = (!matchId || matchId === '');
        var cls = 'replay-modal-game-btn';
        if (isActive) cls += ' active';
        if (isDisabled) cls += ' disabled';
        html += '<button class="' + cls + '" data-game-index="' + i + '">' + t('Game') + ' ' + (i + 1) + '</button>';
    }
    gamesEl.innerHTML = html;

    gamesEl.querySelectorAll('.replay-modal-game-btn:not(.disabled)').forEach(function(btn) {
        btn.addEventListener('click', function() {
            var idx = parseInt(this.getAttribute('data-game-index'));
            switchBo3Game(idx);
        });
    });
}

function switchBo3Game(gameIndex) {
    if (!currentBo3Data) return;
    var matchId = currentBo3Data.matches[gameIndex];
    if (!matchId || matchId === '') return;

    currentBo3Data.activeGame = gameIndex;

    var iframe = document.getElementById('replayIframe');
    var titleEl = document.getElementById('replayModalTitle');
    var extLink = document.getElementById('replayExternalLink');

    titleEl.textContent = bo3GameTitle();
    extLink.href = 'https://replay.pokemonshowdown.com/' + matchId;

    iframe.contentWindow.postMessage({ type: 'loadReplay', replayId: matchId }, '*');
    renderBo3GameButtons();
}

function closeReplayModal() {
    var modal = document.getElementById('replayModal');
    var iframe = document.getElementById('replayIframe');

    modal.classList.remove('active');
    iframe.src = 'about:blank';
    document.body.style.overflow = '';
    currentBo3Data = null;
    document.getElementById('replayModalGames').innerHTML = '';
}

// Close button
document.getElementById('replayModalClose').addEventListener('click', closeReplayModal);

// Close on overlay click
document.getElementById('replayModal').addEventListener('click', function(e) {
    if (e.target === this) closeReplayModal();
});

// Close on Escape key
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') closeReplayModal();
});

// Listen for replay switch requests from the iframe
window.addEventListener('message', function(e) {
    if (e.data && e.data.type === 'switchReplay' && e.data.replayId) {
        var newId = e.data.replayId;

        if (currentBo3Data) {
            var gameIdx = currentBo3Data.matches.indexOf(newId);
            if (gameIdx !== -1) {
                switchBo3Game(gameIdx);
                return;
            }
        }

        var iframe = document.getElementById('replayIframe');
        var extLink = document.getElementById('replayExternalLink');
        extLink.href = 'https://replay.pokemonshowdown.com/' + newId;
        iframe.contentWindow.postMessage({ type: 'loadReplay', replayId: newId }, '*');
    }
});
