library(read.dbc)

caminho_entrada <- "E:/Users/epidemiologia/sistem_of_data_analitic_dengue/data"
caminho_saida   <- "E:/Users/epidemiologia/sistem_of_data_analitic_dengue/csv"

if (!dir.exists(caminho_saida)) {
  dir.create(caminho_saida, recursive = TRUE)
}

arquivos_dbc <- list.files(
  path       = caminho_entrada,
  pattern    = "^DENGBR[0-9]{2}\\.dbc$",
  full.names = TRUE
)

print(arquivos_dbc)
cat("Total arquivos:", length(arquivos_dbc), "\n")

for (arquivo in arquivos_dbc) {
  cat("Lendo arquivo:", arquivo, "\n")
  
  dados <- tryCatch(
    read.dbc(arquivo),
    error = function(e) {
      cat("ERRO ao ler", arquivo, ":", conditionMessage(e), "\n")
      return(NULL)
    }
  )
  
  if (is.null(dados)) next
  
  nome_csv    <- sub("\\.dbc$", ".csv", basename(arquivo))
  caminho_csv <- file.path(caminho_saida, nome_csv)
  
  write.csv(
    x         = dados,
    file      = caminho_csv,
    row.names = FALSE,
    na        = ""
  )
  
  cat("Salvo como:", caminho_csv, "\n\n")
}
