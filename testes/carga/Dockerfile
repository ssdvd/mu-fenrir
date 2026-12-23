FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY carga.csproj .
RUN dotnet restore
COPY Program.cs Roteiro.cs Party.cs ./
RUN dotnet publish -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/runtime:10.0
WORKDIR /app
COPY --from=build /app .
USER 1654
ENTRYPOINT ["dotnet", "carga.dll"]
