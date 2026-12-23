"""What a policy believes about future requests: nothing, a prediction, or the truth.

Every belief answers one question: given the requests seen so far, sample plausible next
requests. Planners differ only in the belief they receive, so a change in completion time
can be attributed to information instead of to a different algorithm.
"""

import numpy as np
import torch
from torch import nn

BINS = 27


def request_numbers(requests):
    return np.array([int(bin_id[1:]) for bin_id in requests])


def _even_draws(samples, rng):
    """One uniform draw per sample, spread evenly over [0, 1) in random order.

    Each sampled step then matches its probabilities closely, which lowers the noise of
    comparing options without changing what is believed.
    """
    return ((rng.permutation(samples) + rng.random(samples)) / samples)[:, None]


class MarkovBelief:
    """Next-request probabilities that depend on at most the latest request."""

    def __init__(self, name, transition):
        self.name = name
        self.transition = np.asarray(transition, dtype=float)
        self.transition = self.transition / self.transition.sum(axis=1, keepdims=True)
        self._cumulative = self.transition.cumsum(axis=1)

    def probabilities(self, history):
        return self.transition[history[-1]]

    def sample(self, history, samples, length, rng):
        latest = np.full(samples, history[-1])
        futures = np.empty((samples, length), dtype=np.int64)
        for step in range(length):
            draws = _even_draws(samples, rng)
            latest = (draws > self._cumulative[latest]).sum(axis=1).clip(0, BINS - 1)
            futures[:, step] = latest
        return futures


def popularity_belief(name, probabilities):
    return MarkovBelief(name, np.tile(probabilities, (BINS, 1)))


def uniform_belief():
    return popularity_belief("uniform", np.ones(BINS))


def frequency_belief(past, *, smoothing=1.0):
    """Count how often each bin was requested."""
    counts = np.bincount(past, minlength=BINS) + smoothing
    return popularity_belief("frequency", counts)


def transition_belief(past, *, smoothing=5.0):
    """Count which request follows which, falling back to frequencies when unseen."""
    popularity = np.bincount(past, minlength=BINS) + 1.0
    pairs = np.zeros((BINS, BINS))
    np.add.at(pairs, (past[:-1], past[1:]), 1)
    return MarkovBelief("transition", pairs + smoothing * popularity / popularity.sum())


class OracleBelief:
    """Knows the actual next requests; samples another belief beyond its reach."""

    def __init__(self, future, known, beyond):
        self.name = f"oracle_{known}"
        self.future = np.asarray(future)
        self.known = known
        self.beyond = beyond

    def sample(self, history, samples, length, rng):
        start = len(history)
        actual = self.future[start : start + min(self.known, length)]
        futures = self.beyond.sample(
            [*history, *actual.tolist()], samples, length, rng
        )
        return np.concatenate(
            [np.tile(actual, (samples, 1)), futures[:, : length - len(actual)]], axis=1
        )


class NeuralBelief:
    """A small MLP over the latest three requests, trained only on past requests."""

    context = 3

    def __init__(self, past, *, seed, max_epochs=200, patience=15):
        self.name = "neural"
        windows = np.lib.stride_tricks.sliding_window_view(past, self.context + 1)
        inputs, labels = windows[:, :-1], torch.from_numpy(windows[:, -1].copy())
        features = self._features(inputs)
        held_out = max(len(labels) // 5, 1)
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.network = nn.Sequential(
                nn.Linear(self.context * BINS, 64), nn.ReLU(), nn.Linear(64, BINS)
            )
            optimizer = torch.optim.Adam(
                self.network.parameters(), lr=1e-3, weight_decay=1e-4
            )
            loss_of = nn.functional.cross_entropy
            best, best_state, stale = np.inf, None, 0
            for _ in range(max_epochs):
                for batch in torch.randperm(len(labels) - held_out).split(128):
                    optimizer.zero_grad()
                    loss_of(self.network(features[batch]), labels[batch]).backward()
                    optimizer.step()
                with torch.no_grad():
                    loss = loss_of(
                        self.network(features[-held_out:]), labels[-held_out:]
                    ).item()
                if loss < best:
                    best, stale = loss, 0
                    best_state = {
                        name: value.clone()
                        for name, value in self.network.state_dict().items()
                    }
                else:
                    stale += 1
                if stale == patience:
                    break
            self.network.load_state_dict(best_state)

    def _features(self, windows):
        """Requests before the start of the day are unknown and encoded as zeros."""
        encoded = np.zeros((len(windows), self.context, BINS + 1), dtype=np.float32)
        rows, columns = np.indices(windows.shape)
        encoded[rows, columns, windows] = 1  # -1 selects the spare last column
        return torch.from_numpy(encoded[:, :, :BINS].reshape(len(windows), -1))

    def _window(self, history):
        recent = list(history[-self.context :])
        return [-1] * (self.context - len(recent)) + recent

    @torch.no_grad()
    def _next(self, windows):
        logits = self.network(self._features(windows))
        return torch.softmax(logits, dim=1).numpy().astype(float)

    def probabilities(self, history):
        return self._next(np.array([self._window(history)]))[0]

    def sample(self, history, samples, length, rng):
        windows = np.tile(self._window(history), (samples, 1))
        futures = np.empty((samples, length), dtype=np.int64)
        for step in range(length):
            cumulative = self._next(windows).cumsum(axis=1)
            latest = (_even_draws(samples, rng) > cumulative).sum(axis=1)
            futures[:, step] = latest.clip(0, BINS - 1)
            windows = np.concatenate([windows[:, 1:], futures[:, step : step + 1]], 1)
        return futures


def prediction_quality(belief, requests):
    """Mean surprise in nats and top-3 hit rate for every next request of one day."""
    surprise, hits = [], []
    for position in range(1, len(requests)):
        probabilities = belief.probabilities(requests[:position].tolist())
        actual = requests[position]
        surprise.append(-np.log(max(probabilities[actual], 1e-12)))
        hits.append(actual in np.argsort(-probabilities, kind="stable")[:3])
    return {"log_loss": float(np.mean(surprise)), "top3": float(np.mean(hits))}
