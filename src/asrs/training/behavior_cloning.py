"""BC updates a supplied model; observation and simulator ownership stay elsewhere."""

import math

import torch
from torch.nn import functional as F

from asrs.inference.actions import mask_logits
from asrs.inference.observation import encode_contexts
from asrs.training.records import context_from_record


def decision_tensors(records, encoder, *, device="cpu"):
    if not records:
        raise ValueError("empty_decision_split")
    contexts = [context_from_record(record["context"]) for record in records]
    features, masks = encode_contexts(encoder, contexts)
    labels = torch.tensor(
        [record["teacher_action_index"] for record in records], dtype=torch.long
    )
    if not masks.gather(1, labels[:, None]).all():
        raise ValueError("illegal_teacher_label")
    features = {name: value.to(device) for name, value in features.items()}
    return features, masks.to(device), labels.to(device)


@torch.inference_mode()
def batch_metrics(model, features, masks, labels):
    logits = mask_logits(model(features), masks)
    loss = F.cross_entropy(logits, labels).item()
    if not math.isfinite(loss):
        raise ValueError("nonfinite_evaluation_loss")
    agreement = (logits.argmax(-1) == labels).sum().item() / len(labels)
    return loss, agreement


def fit(model, encoder, train_records, validation_records, config):
    """Compare full-split metrics at epoch zero and after each optimization epoch."""
    device = next(iter(model.state_dict().values())).device
    train_data = decision_tensors(train_records, encoder, device=device)
    validation_data = decision_tensors(validation_records, encoder, device=device)
    train_features, train_masks, train_labels = train_data
    trainable = [
        parameter for parameter in model.parameters() if parameter.requires_grad
    ]
    trainable_count = sum(parameter.numel() for parameter in trainable)

    def measure_epoch(epoch):
        model.eval()
        train_loss, train_agreement = batch_metrics(model, *train_data)
        val_loss, val_agreement = batch_metrics(model, *validation_data)
        return {
            "epoch": epoch,
            "train_loss": train_loss,
            "train_exact_agreement": train_agreement,
            "validation_loss": val_loss,
            "validation_exact_agreement": val_agreement,
        }

    history = [measure_epoch(0)]
    best_loss, best_epoch = history[0]["validation_loss"], 0
    best_state = {
        key: value.detach().clone() for key, value in model.state_dict().items()
    }
    epochs = config["epochs"] if trainable else 0
    if trainable:
        optimizer = torch.optim.Adam(trainable, lr=config["learning_rate"])
        generator = torch.Generator().manual_seed(config["seed"])
        for epoch in range(1, epochs + 1):
            model.train()
            order = torch.randperm(len(train_labels), generator=generator).to(device)
            for indices in order.split(config["batch_size"]):
                features = {
                    name: value[indices] for name, value in train_features.items()
                }
                logits = mask_logits(model(features), train_masks[indices])
                loss = F.cross_entropy(logits, train_labels[indices])
                if not torch.isfinite(loss):
                    raise ValueError("nonfinite_training_loss")
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
            metrics = measure_epoch(epoch)
            history.append(metrics)
            if metrics["validation_loss"] < best_loss:
                best_loss, best_epoch = metrics["validation_loss"], epoch
                best_state = {
                    key: value.detach().clone()
                    for key, value in model.state_dict().items()
                }
    model.load_state_dict(best_state)
    model.eval()
    if trainable:
        selection = "minimum_validation_cross_entropy_then_earliest_epoch"
    else:
        selection = "fixed_reference_no_optimization"
    return {
        "selection": selection,
        "trainable_parameters": trainable_count,
        "fixed_coefficients": sum(value.numel() for value in model.buffers()),
        "epochs_trained": epochs,
        "first_perfect_validation_epoch": next(
            (row["epoch"] for row in history if row["validation_exact_agreement"] == 1),
            None,
        ),
        "best_epoch": best_epoch,
        "best_validation_loss": best_loss,
        "train_decisions": len(train_labels),
        "validation_decisions": len(validation_data[2]),
        "history": history,
    }
