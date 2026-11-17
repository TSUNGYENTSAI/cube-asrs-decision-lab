"""BC updates a supplied model; observation and simulator ownership stay elsewhere."""

import torch
from torch.nn import functional as F

from asrs.inference.actions import mask_logits
from asrs.inference.observation import encode_contexts
from asrs.training.demonstrations import context_from_record


def decision_tensors(records, encoder):
    if not records:
        raise ValueError("empty_decision_split")
    contexts = [context_from_record(record["context"]) for record in records]
    features, masks = encode_contexts(encoder, contexts)
    labels = torch.tensor(
        [record["teacher_action_index"] for record in records], dtype=torch.long
    )
    if not masks.gather(1, labels[:, None]).all():
        raise ValueError("illegal_teacher_label")
    return features, masks, labels


def fit(model, encoder, train_records, validation_records, config):
    """CPU BC. Select lowest validation CE; exact ties keep the earliest epoch."""
    train_features, train_masks, train_labels = decision_tensors(train_records, encoder)
    val_features, val_masks, val_labels = decision_tensors(validation_records, encoder)
    optimizer = torch.optim.Adam(model.parameters(), lr=config["learning_rate"])
    generator = torch.Generator().manual_seed(config["seed"])
    history = []
    best_loss = float("inf")
    best_state, best_epoch = None, None
    for epoch in range(1, config["epochs"] + 1):
        model.train()
        order = torch.randperm(len(train_labels), generator=generator)
        total_loss = 0.0
        for indices in order.split(config["batch_size"]):
            features = {name: value[indices] for name, value in train_features.items()}
            logits = mask_logits(model(features), train_masks[indices])
            loss = F.cross_entropy(logits, train_labels[indices])
            if not torch.isfinite(loss):
                raise ValueError("nonfinite_training_loss")
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(indices)
        model.eval()
        with torch.inference_mode():
            val_logits = mask_logits(model(val_features), val_masks)
            validation_loss = F.cross_entropy(val_logits, val_labels).item()
            agreement = (val_logits.argmax(-1) == val_labels).float().mean().item()
        if not torch.isfinite(torch.tensor(validation_loss)):
            raise ValueError("nonfinite_validation_loss")
        history.append(
            {
                "epoch": epoch,
                "train_loss": total_loss / len(train_labels),
                "validation_loss": validation_loss,
                "validation_exact_agreement": agreement,
            }
        )
        if validation_loss < best_loss:
            best_loss, best_epoch = validation_loss, epoch
            best_state = {
                key: value.detach().clone() for key, value in model.state_dict().items()
            }
    model.load_state_dict(best_state)
    model.eval()
    return {
        "selection": "minimum_validation_cross_entropy_then_earliest_epoch",
        "best_epoch": best_epoch,
        "best_validation_loss": best_loss,
        "train_decisions": len(train_labels),
        "validation_decisions": len(val_labels),
        "history": history,
    }
