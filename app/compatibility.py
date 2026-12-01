"""Normalize known legacy system text without changing user-provided data."""

LEGACY_STATES = {
    "fila": "queued",
    "executando": "running",
    "adiado": "deferred",
    "cancelado": "cancelled",
    "conclu\u00eddo": "completed",
    "falha": "failed",
    "solicitado": "requested",
    "negado": "denied",
    "revertido": "rolled_back",
    "interrompido": "interrupted",
}
LEGACY_FIELDS = {
    "antes": "before",
    "depois": "after",
    "alterado": "changed",
    "ativado": "enabled",
    "arquivo": "file",
    "nome": "name",
    "origem": "source",
    "plataforma": "platform",
    "conex\u00e3o": "connection",
    "c\u00f3pia": "copy",
    "revis\u00e3o": "revision",
    "entradas": "entries",
    "conta": "account",
    "senha": "password",
}


def operation_record(record):
    result = dict(record)
    for key in ("state", "outcome"):
        if key in result:
            result[key] = LEGACY_STATES.get(result[key], result[key])
    if isinstance(result.get("actor"), dict) and result["actor"].get("id") == "system":
        result["actor"] = result["actor"] | {"username": "system"}
    if result.get("operation") == "image-update" and result.get("resource") == "imagem Docker":
        result["resource"] = "Docker image"
    if isinstance(result.get("changes"), dict):
        result["changes"] = change_fields(result["changes"])
    return result


def change_fields(value):
    if isinstance(value, dict):
        return {LEGACY_FIELDS.get(key, key): change_fields(item) for key, item in value.items()}
    # Values may be user names, passwords-redacted text, or plugin settings.
    return value


# Exact legacy host-service messages only; never translate arbitrary user text.
LEGACY_UPDATER_MESSAGES = {
    "Validando a instala\u00e7\u00e3o atual, sem trocar a imagem.": "Verifying the current installation without switching images.",
    "Atualiza\u00e7\u00e3o solicitada.": "Update requested.",
    "Baixando a imagem Docker.": "Downloading the Docker image.",
    "Validando a nova imagem.": "Validating the new image.",
    "Parando o jogo graciosamente.": "Stopping the game gracefully.",
    "Criando backup antes da troca.": "Creating a backup before switching.",
    "Aplicando a nova imagem; o painel pode desconectar.": "Applying the new image; the panel may disconnect.",
    "Verificando o painel e o estado desejado do jogo.": "Checking the panel and desired game state.",
    "Tentando retornar \u00e0 imagem anterior.": "Trying to restore the previous image.",
    "Pronto para atualizar pelo painel.": "Ready to update through the panel.",
    "Solicita\u00e7\u00e3o inv\u00e1lida.": "Invalid request.",
    "Atualiza\u00e7\u00e3o conclu\u00edda; estado desejado do jogo preservado.": "Update complete; desired game state preserved.",
    "O servi\u00e7o foi interrompido durante a atualiza\u00e7\u00e3o. Confira o servidor antes de tentar novamente.": "The service was interrupted during the update. Check the server before trying again.",
    "Uma atualiza\u00e7\u00e3o j\u00e1 est\u00e1 em andamento.": "An update is already in progress.",
    "Aguarde um minuto antes de solicitar outra atualiza\u00e7\u00e3o.": "Wait one minute before requesting another update.",
    "Atualiza\u00e7\u00e3o da imagem n\u00e3o foi conclu\u00edda": "Image update did not complete",
    "Atualiza\u00e7\u00e3o n\u00e3o conclu\u00edda. Consulte os logs do servi\u00e7o no host.": "Update did not complete. Check the host service logs.",
    "O jogo n\u00e3o confirmou prontid\u00e3o no prazo. Confira o diagn\u00f3stico do jogo e os logs do servi\u00e7o.": "The game did not become ready before the deadline. Check game diagnostics and service logs.",
    "A imagem anterior foi reaplicada, mas o jogo n\u00e3o confirmou prontid\u00e3o. \u00c9 necess\u00e1rio concluir a recupera\u00e7\u00e3o no host antes de tentar novamente.": "The previous image was reapplied, but the game did not become ready. Complete recovery on the host before trying again.",
    "Uma atualiza\u00e7\u00e3o anterior ficou incompleta. \u00c9 necess\u00e1rio concluir a recupera\u00e7\u00e3o no host antes de tentar novamente.": "A previous update is incomplete. Complete recovery on the host before trying again.",
    "Acesso negado.": "Access denied.",
    "Opera\u00e7\u00e3o indispon\u00edvel.": "Operation unavailable.",
    "Corpo inv\u00e1lido.": "Invalid request body.",
    "Hist\u00f3rico do agente indispon\u00edvel; confira o servi\u00e7o no host.": "Agent history unavailable; check the host service.",
    "Atualiza\u00e7\u00e3o em andamento.": "Update in progress.",
    "Falha ao persistir progresso; atualiza\u00e7\u00e3o continuar\u00e1": "Could not persist progress; update will continue",
    "Outra atualiza\u00e7\u00e3o est\u00e1 em andamento no host.": "Another update is running on the host.",
    "Falha ao criar worker": "Could not create worker",
    "Falha ao gravar resultado do agente": "Could not write agent result",
    "N\u00e3o foi poss\u00edvel registrar a atualiza\u00e7\u00e3o no host.": "Could not record the update on the host.",
    "N\u00e3o foi poss\u00edvel iniciar a atualiza\u00e7\u00e3o.": "Could not start the update.",
    "Atualiza\u00e7\u00e3o falhou; imagem anterior restaurada.": "Update failed; previous image restored.",
}


def updater_message(value):
    return LEGACY_UPDATER_MESSAGES.get(value, value) if isinstance(value, str) else value
